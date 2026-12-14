"""Synthetic subprocess fixtures. Deliberate exit only for child code in a new tmp directory."""
import json
import os
from pathlib import Path
import selectors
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
    result = SyntheticJournal(Path(p)).record_prearm(json.loads(pin))
    if mode == "commit_then_exit":
        if result["reason"] != "LOCAL_MARKER_ONLY":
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
        return [sys.executable, "-B", str(Path(__file__).resolve()),
                "--child", str(self.p), mode, json.dumps(pin)]

    def hold(self, row):
        self.assertEqual(row["state"],"HOLD")
        self.assertFalse(any(row[k] for k in ("listener_allowed","dispatch","retry","qualification")))

    def test_wrong_lineage_for_same_attempt(self):
        self.j.record_prearm(self.pin)
        moved=self.pin|{"lineage":"a"*64}
        row=self.j.record_prearm(moved)
        self.hold(row)
        self.assertEqual(row["reason"],"ATTEMPT_OTHER_LINEAGE")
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
        moved=self.pin|{"lineage":"a"*64,"boot":"b"*64}
        row=self.j.record_prearm(moved)
        self.hold(row)
        self.assertEqual(row["reason"],"ATTEMPT_OTHER_LINEAGE")
        self.assertEqual(self.rows(),[(self.pin["lineage"],self.pin["attempt"])])

    def test_distinct_processes_race_across_lineages(self):
        ps=[]
        pins=[self.pin|{"lineage":format(i,"x")*64} for i in range(7,13)]
        try:
            with selectors.DefaultSelector() as sel:
                for pin in pins:
                    p=subprocess.Popen(self.cmd("race",pin),stdin=subprocess.PIPE,
                                       stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
                    ps.append(p)
                    sel.register(p.stdout,selectors.EVENT_READ)
                while sel.get_map():
                    ready=sel.select(timeout=10)
                    self.assertTrue(ready, "child did not become ready")
                    for key,_ in ready:
                        self.assertEqual(key.fileobj.readline(),"ready\n")
                        sel.unregister(key.fileobj)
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
            self.assertEqual(rows.count("LOCAL_MARKER_ONLY"),1)
            self.assertTrue(set(rows)<={"LOCAL_MARKER_ONLY","ATTEMPT_OTHER_LINEAGE",
                                      "BAD_OR_UNAVAILABLE_JOURNAL"})
            self.assertEqual(len(self.rows()),1)
            self.assertEqual(self.rows()[0][1],self.pin["attempt"])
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
