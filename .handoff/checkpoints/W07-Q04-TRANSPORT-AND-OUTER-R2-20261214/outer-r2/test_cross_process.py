"""Synthetic subprocess fixtures. Deliberate exit only for child code in a new tmp directory."""
import json
import os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from admission_journal import Fields, SyntheticJournal


def child(p, mode, pin):
    if mode == "race":
        print("ready", flush=True)
        if sys.stdin.readline() != "go\n":
            raise SystemExit(40)
    journal = SyntheticJournal(Path(p))
    if mode == "race":
        # Observe, never retry or replace, the real zero-wait transaction.
        # Only verified SQLITE_BUSY is an admissible fail-fast race outcome.
        transaction = journal._transaction
        busy = False

        @contextmanager
        def observed():
            nonlocal busy
            try:
                with transaction() as db:
                    yield db
            except sqlite3.OperationalError as exc:
                code = getattr(exc, "sqlite_errorcode", None)
                # Python 3.10 does not expose SQLite result codes.
                busy = (str(exc) == "database is locked" if code is None else
                        (code & 0xff) == sqlite3.SQLITE_BUSY)
                raise

        journal._transaction = observed
    if mode == "mock_commit_then_exit":
        result = journal.record_mock_receipt(json.loads(pin))
        expected = "MOCK_RECEIPT_ONLY"
    else:
        result = journal.record_prearm(json.loads(pin))
        expected = "LOCAL_MARKER_ONLY"
    if mode == "race" and result["reason"] == "BAD_OR_UNAVAILABLE_JOURNAL":
        if not busy:
            raise AssertionError("non-contention journal failure")
        result["reason"] = "FIXTURE_OBSERVED_BUSY"
    if mode in {"commit_then_exit", "mock_commit_then_exit"}:
        if result["reason"] != expected:
            raise SystemExit(42)
        os._exit(73)
    print(json.dumps(result), flush=True)


class Processes(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.p = Path(root.name)
        self.j = SyntheticJournal(self.p)
        self.j.provision_fixture()
        self.pin = dict(zip(Fields, (str(i)*64 for i in range(1,7))))

    def rows(self):
        db=sqlite3.connect(self.p/"nc05-synthetic-outer.sqlite")
        try:
            return db.execute("SELECT lineage,attempt FROM prearm").fetchall()
        finally:
            db.close()

    def cmd(self, mode, pin):
        return [sys.executable, "-B", "-E", "-s", "-S", str(Path(__file__).resolve()),
                "--child", str(self.p), mode, json.dumps(pin)]

    def hold(self, row):
        self.assertEqual(row["state"],"HOLD")
        self.assertFalse(any(row[k] for k in ("listener_allowed","dispatch","retry","qualification")))

    def test_wrong_lineage_for_same_attempt(self):
        # Independent positive and duplicate controls in a fresh, uncontended
        # fixture. A fully denied concurrent wave cannot satisfy this test.
        moved=self.pin|{"lineage":"a"*64}
        for pin, expected in ((self.pin, "LOCAL_MARKER_ONLY"),
                              (moved, "ATTEMPT_OTHER_LINEAGE")):
            r = subprocess.run(self.cmd("single", pin), capture_output=True,
                               text=True, timeout=15)
            self.assertEqual(r.returncode, 0, r.stderr)
            row = json.loads(r.stdout)
            self.hold(row)
            self.assertEqual(row["reason"], expected)
        self.assertEqual(self.j.record_mock_receipt(moved)["reason"],"NOT_EXACT_PREARM")
        self.assertEqual(self.rows(),[(self.pin["lineage"],self.pin["attempt"])])

    def test_distinct_lineage_and_attempt_not_equivalent(self):
        self.j.record_prearm(self.pin)
        row=self.j.record_prearm(self.pin|{"lineage":"a"*64,"attempt":"b"*64})
        self.hold(row)
        self.assertEqual(row["reason"],"LOCAL_MARKER_ONLY")
        self.assertEqual(len(self.rows()),2)

    def test_process_exit_after_commit_before_ack(self):
        r=subprocess.run(self.cmd("commit_then_exit",self.pin),capture_output=True,text=True,timeout=15)
        self.assertEqual(r.returncode,73)
        self.assertEqual(r.stdout,"")
        readback = SyntheticJournal(self.p).reconcile_attempt(self.pin)
        self.hold(readback)
        self.assertEqual(readback["phase"], "PREARMED_UNRESOLVED")
        moved=self.pin|{"lineage":"a"*64,"boot":"b"*64}
        row=self.j.record_prearm(moved)
        self.hold(row)
        self.assertEqual(row["reason"],"ATTEMPT_OTHER_LINEAGE")
        self.assertEqual(self.rows(),[(self.pin["lineage"],self.pin["attempt"])])

    def test_process_exit_after_mock_receipt_before_ack(self):
        self.assertEqual(self.j.record_prearm(self.pin)["reason"], "LOCAL_MARKER_ONLY")
        r = subprocess.run(self.cmd("mock_commit_then_exit", self.pin),
                           capture_output=True, text=True, timeout=15)
        self.assertEqual(r.returncode, 73, r.stderr)
        self.assertEqual(r.stdout, "")
        readback = SyntheticJournal(self.p).reconcile_attempt(self.pin)
        self.hold(readback)
        self.assertEqual(readback["phase"], "RECEIVED_UNRESOLVED")

    def test_distinct_processes_race_across_lineages(self):
        self._race()

    def test_shared_reader_forces_all_busy(self):
        # A held rollback-journal read lock prevents every zero-wait COMMIT.
        db = sqlite3.connect(self.p / "nc05-synthetic-outer.sqlite", timeout=0.0)
        try:
            db.execute("BEGIN")
            self.assertEqual(db.execute("SELECT count(*) FROM prearm").fetchone(), (0,))
            self.assertEqual(self._race(), ["FIXTURE_OBSERVED_BUSY"] * 6)
        finally:
            db.close()
        self.assertEqual(self.rows(), [])

    def _race(self):
        ps=[]
        pins=[self.pin|{"lineage":format(i,"x")*64} for i in range(7,13)]
        try:
            # Windows selectors support sockets but not subprocess pipes.
            # A single blocking reader per child preserves the all-ready
            # barrier. Kill our own fixture children on timeout *before*
            # waiting for executor shutdown, so no blocked read can hang it.
            with ThreadPoolExecutor(max_workers=len(pins)) as pool:
                try:
                    readers=[]
                    for pin in pins:
                        p=subprocess.Popen(self.cmd("race",pin),stdin=subprocess.PIPE,
                                           stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
                        ps.append(p)
                        readers.append(pool.submit(p.stdout.readline))
                    for ready in readers:
                        self.assertEqual(ready.result(timeout=15),"ready\n")
                except BaseException:
                    for p in ps:
                        if p.poll() is None:
                            p.kill()
                    raise
            for p in ps:
                p.stdin.write("go\n")
                p.stdin.flush()
            rows=[]
            for p in ps:
                out,err=p.communicate(timeout=15)
                self.assertEqual(p.returncode,0,err)
                row=json.loads(out)
                self.hold(row)
                rows.append(row["reason"])
            # timeout=0 guarantees exclusion, not progress: even the first
            # writer can encounter a busy commit. Match its durable identity,
            # or require every contender to have seen busy and no row at all.
            self.assertLessEqual(rows.count("LOCAL_MARKER_ONLY"), 1)
            self.assertTrue(set(rows) <= {"LOCAL_MARKER_ONLY", "ATTEMPT_OTHER_LINEAGE",
                                          "FIXTURE_OBSERVED_BUSY"})
            if "LOCAL_MARKER_ONLY" in rows:
                winner = pins[rows.index("LOCAL_MARKER_ONLY")]
                self.assertEqual(self.rows(), [(winner["lineage"], winner["attempt"])])
            else:
                self.assertEqual(rows, ["FIXTURE_OBSERVED_BUSY"] * len(pins))
                self.assertEqual(self.rows(), [])
            return rows
        finally:
            for p in ps:
                if p.poll() is None:
                    p.kill()
                p.communicate(timeout=10)


if __name__ == "__main__":
    if len(sys.argv)==5 and sys.argv[1]=="--child":
        child(*sys.argv[2:])
    else:
        unittest.main()
