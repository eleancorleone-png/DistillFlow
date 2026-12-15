"""Windows integration tests. All task effects happen in isolated child interpreters."""
import contextlib
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
import uuid


ROOT = Path(__file__).resolve().parent
ENTRY = ROOT / "file_personal_r30.py"
PY = [sys.executable, "-I", "-S", "-B"]
FIXTURE = bytes(range(256)) * 513 + b"\x00R30\r\n\xff\x1a"
LIMIT = 16 * 1024 * 1024
EVIDENCE = {}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def key():
    return "p30:" + str(uuid.uuid4())


def wait_for(condition, seconds=25):
    deadline = time.monotonic() + seconds
    while not condition():
        if time.monotonic() >= deadline:
            raise AssertionError("Timed out waiting for child synchronization")
        time.sleep(0.01)


def child(mode, directory, *argv):
    # Instrument only the test process. No test switches in the entry point.
    spec = importlib.util.spec_from_file_location("personal", ENTRY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    root = Path(directory)
    pid = str(os.getpid())

    def signal(stage):
        (root / (pid + "." + stage)).touch(exist_ok=False)

    def pause(stage):
        signal(stage)
        wait_for((root / "release").exists, 60)

    original_create = module.create_file
    original_read = module.read_file
    original_source = module.read_source

    def observe_create(path, *args):
        if Path(path) == Path(argv[-1]):
            signal("open")
        return original_create(path, *args)

    def observe_read(*args):
        if not (root / (pid + ".read")).exists():
            signal("read")
            if mode == "race":
                pause("reading")
        return original_read(*args)

    def observe_source(*args):
        signal("attempt")
        return original_source(*args)

    module.create_file = observe_create
    module.read_file = observe_read
    module.read_source = observe_source
    if mode == "race":
        signal("ready")
        wait_for((root / "start").exists)
    if mode == "before":
        original_append = module.append_delivery

        def before(db, *args):
            original_append(db, *args)
            if not db.in_transaction or any(db.execute("SELECT count(*) FROM " + table).fetchone()
                                            != (1,) for table in ("payloads", "receipts")):
                raise AssertionError("No uncommitted effect")
            pause("uncommitted")

        module.append_delivery = before
    if mode == "after":
        def after(*args):
            pause("committed")
        module.inspect_task = after
    if mode == "unstable":
        original_snapshot = module.snapshot
        def unstable(handle):
            snap = original_snapshot(handle)
            if (root / (pid + ".read")).exists():
                return (*snap[:3], snap[3] + 1, snap[4])
            return snap
        module.snapshot = unstable
    if mode == "rollback":
        original_append = module.append_delivery
        def broken(db, *args):
            original_append(db, *args)
            raise sqlite3.DatabaseError("test rollback")
        module.append_delivery = broken
    return module.main(list(argv))


class Integration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="r30-", dir=ROOT)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = self.root / "project #1.p30db"
        self.source = self.root / "ordinary file.bin"
        self.source.write_bytes(FIXTURE)
        self.project, self.task = key(), key()
        self.pin = self.cli("CREATED", "init", self.db, self.project)["store"]
        self.ids = [self.db, self.project, self.pin, self.task]
        self.binding = self.ids + [sha(FIXTURE), str(len(FIXTURE))]

    def run_cli(self, *args):
        return subprocess.run([*PY, ENTRY, *args], capture_output=True, timeout=45)

    def decode(self, expected, rc, stdout, stderr):
        self.assertEqual(stderr, b"")
        answer = json.loads(stdout)
        self.assertEqual(answer["status"], expected, answer)
        self.assertEqual(rc, 0 if expected in ("NEW", "DELIVERED", "CREATED") else 2, answer)
        return answer

    def cli(self, expected, *args):
        proc = self.run_cli(*args)
        return self.decode(expected, proc.returncode, proc.stdout, proc.stderr)

    def admit(self):
        self.cli("NEW", "admit", *self.binding)

    def deliver(self):
        return self.cli("DELIVERED", "deliver", *self.binding, self.source)

    def retrieve(self, expected=FIXTURE):
        proc = self.run_cli("retrieve", *self.ids)
        self.assertEqual((proc.returncode, proc.stderr), (0, b""))
        self.assertEqual(proc.stdout, expected)

    def blocked_retrieve(self, status="HOLD"):
        proc = self.run_cli("retrieve", *self.ids)
        self.assertEqual((proc.returncode, proc.stdout), (2, b""))
        self.assertEqual(json.loads(proc.stderr)["status"], status)

    def spawn(self, mode, binding=None):
        proc = subprocess.Popen([*PY, __file__, "--child", mode, self.root, "deliver",
                                 *(binding or self.binding), self.source],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        def cleanup():
            if proc.poll() is None:
                proc.kill()
            proc.communicate(timeout=10)
        self.addCleanup(cleanup)
        return proc

    def probed(self, expected, binding=None, mode="probe", attempted=False):
        proc = self.spawn(mode, binding)
        out, err = proc.communicate(timeout=30)
        for stage in ("attempt", "open", "read"):
            self.assertEqual((self.root / f"{proc.pid}.{stage}").exists(), attempted, stage)
        return self.decode(expected, proc.returncode, out, err)

    def kill_at(self, mode, stage):
        proc = self.spawn(mode)
        marker = self.root / f"{proc.pid}.{stage}"
        wait_for(lambda: marker.exists() or proc.poll() is not None)
        if not marker.exists():
            self.fail(str(proc.communicate()))
        self.assertTrue((self.root / f"{proc.pid}.read").exists())
        self.assertIsNone(proc.poll())
        proc.kill()  # TerminateProcess, no Python unwinding or SQLite close.
        out, err = proc.communicate(timeout=10)
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual((out, err), (b"", b""))
        EVIDENCE[self._testMethodName] = dict(pid=proc.pid, stage=stage, exit=proc.returncode)

    def counts(self):
        with contextlib.closing(sqlite3.connect(self.db.as_uri() + "?mode=ro", uri=True)) as db:
            return [db.execute("SELECT count(*) FROM " + t).fetchone()[0]
                    for t in ("requests", "reservations", "payloads", "receipts")]

    def reserved(self):
        reply = self.cli("HOLD", "inspect", *self.ids)
        self.assertEqual(reply.get("state"), "RESERVED", reply)
        self.assertEqual(self.counts(), [1, 1, 0, 0])
        self.probed("HOLD")
        self.blocked_retrieve()

    def test_binary_delivery_and_independent_verification(self):
        self.admit()
        delivery = self.deliver()
        self.source.unlink()
        before = (sha(self.db.read_bytes()), self.db.stat().st_mtime_ns)
        self.assertEqual(self.cli("DELIVERED", "inspect", *self.ids), delivery)
        self.retrieve()
        with contextlib.closing(sqlite3.connect(self.db.as_uri() + "?mode=ro", uri=True)) as db:
            self.assertEqual(db.execute("PRAGMA journal_mode").fetchone(), ("delete",))
            body, checksum, data = db.execute(
                "SELECT body,checksum,data FROM receipts JOIN payloads USING(task) WHERE task=?",
                (self.task,)).fetchone()
        self.assertEqual(data, FIXTURE)
        self.assertEqual(checksum, sha(body.encode()))
        self.assertEqual(delivery["receipt_sha256"], checksum)
        receipt = json.loads(body)
        self.assertEqual(receipt, delivery["receipt"])
        for field, value in dict(project=self.project, task=self.task, store=self.pin,
                                 actual_bytes=len(FIXTURE), actual_sha256=sha(FIXTURE),
                                 expected_bytes=len(FIXTURE), expected_sha256=sha(FIXTURE)).items():
            self.assertEqual(receipt[field], value)
        self.assertEqual(before, (sha(self.db.read_bytes()), self.db.stat().st_mtime_ns))
        EVIDENCE["comparison"] = dict(bytes=len(data), sha256=sha(data), receipt_sha256=checksum)
        self.probed("REJECTED")
        self.cli("REJECTED", "admit", *self.binding)
        self.assertEqual(self.counts(), [1, 1, 1, 1])

    def test_concurrent_processes_one_read(self):
        self.admit()
        peers = [self.spawn("race") for _ in range(5)]
        wait_for(lambda: len(list(self.root.glob("*.ready"))) == len(peers))
        (self.root / "start").touch()
        wait_for(lambda: len(list(self.root.glob("*.reading"))) >= 1)
        wait_for(lambda: sum(p.poll() is not None for p in peers) == len(peers) - 1)
        self.assertEqual(self.counts(), [1, 1, 0, 0])
        self.assertEqual(self.cli("HOLD", "inspect", *self.ids)["state"], "RESERVED")
        with self.assertRaises(PermissionError):
            self.source.open("r+b").close()
        (self.root / "release").touch()
        statuses = []
        for proc in peers:
            out, err = proc.communicate(timeout=25)
            status = json.loads(out)["status"]
            self.decode(status, proc.returncode, out, err)
            statuses.append(status)
        self.assertEqual(sorted(statuses), ["DELIVERED"] + ["HOLD"] * 4)
        events = {s: len(list(self.root.glob("*." + s))) for s in ("attempt", "open", "read")}
        self.assertEqual(events, dict(attempt=1, open=1, read=1))
        self.assertEqual(self.counts(), [1, 1, 1, 1])
        self.retrieve()
        EVIDENCE["race"] = dict(statuses=statuses, **events)

    def test_kill_before_commit(self):
        self.admit()
        self.kill_at("before", "uncommitted")
        self.source.unlink()
        self.cli("HOLD", "inspect", *self.ids)
        self.probed("HOLD")  # A normal rw open permits native hot-journal recovery.
        self.reserved()

    def test_kill_with_spilled_transaction(self):
        large = FIXTURE * 48
        self.source.write_bytes(large)
        self.binding[-2:] = [sha(large), str(len(large))]
        self.admit()
        self.kill_at("before", "uncommitted")
        self.assertTrue(Path(str(self.db) + "-journal").exists())
        self.assertGreater(self.db.stat().st_size, 1024 * 1024)
        response = self.cli("HOLD", "inspect", *self.ids)
        EVIDENCE[self._testMethodName]["ro_after_kill"] = response.get("reason", response.get("state"))
        self.probed("HOLD")
        self.reserved()

    def test_kill_after_commit_before_reply(self):
        self.admit()
        self.kill_at("after", "committed")
        self.source.unlink()
        self.cli("DELIVERED", "inspect", *self.ids)
        self.retrieve()
        self.probed("REJECTED")
        self.assertEqual(self.counts(), [1, 1, 1, 1])

    def test_unknown_missing_and_busy(self):
        self.probed("UNKNOWN")
        self.blocked_retrieve("UNKNOWN")
        self.admit()
        with contextlib.closing(sqlite3.connect(self.db)) as db:
            db.execute("BEGIN IMMEDIATE")
            reply = self.probed("HOLD")
            self.assertIn(reply["reason"], ("SQLITE_BUSY", "SQLITE_LOCKED"))
        self.assertEqual(self.counts(), [1, 0, 0, 0])
        self.db.rename(self.root / "parked.p30db")
        self.probed("HOLD")
        self.cli("HOLD", "inspect", *self.ids)
        self.assertFalse(self.db.exists())

    def test_changed_binding_missing_source(self):
        self.admit()
        self.source.unlink()
        for binding in (self.ids + ["0" * 64, str(len(FIXTURE))], self.binding[:-1] + ["0"]):
            self.assertEqual(self.probed("REJECTED", binding)["reason"], "BINDING_CHANGED")
            self.cli("REJECTED", "admit", *binding)
        self.cli("NEW", "inspect", *self.ids)
        self.cli("HOLD", "deliver", *self.binding, self.source)
        self.source.write_bytes(FIXTURE)
        self.reserved()

    def test_namespace_and_pins(self):
        self.admit()
        for index, bad in [(1, "R29:project"), (2, "legacy"), (3, "r26:abc"),
                           (3, "p30:" + "0" * 36), (3, self.task[4:]), (3, self.project),
                           (4, "z" * 64), (5, "-1"), (5, "01"), (5, str(LIMIT + 1))]:
            binding = self.binding.copy()
            binding[index] = bad
            self.probed("REJECTED", binding)
        for index, wrong in [(1, key()), (2, "p30s:" + "0" * 64 + self.pin[69:])]:
            binding = self.binding.copy()
            binding[index] = wrong
            self.probed("HOLD", binding)
        self.assertEqual(self.counts(), [1, 0, 0, 0])

    def test_no_reinit_or_replacement(self):
        self.admit()
        self.cli("HOLD", "init", self.db, self.project)
        self.cli("NEW", "inspect", *self.ids)
        saved = self.db.rename(self.root / "saved.p30db")
        shutil.copyfile(saved, self.db)
        self.assertEqual(self.probed("HOLD")["reason"], "STORE_FILE")
        self.blocked_retrieve()

    def test_hard_link_source(self):
        self.admit()
        os.link(self.source, self.root / "alias.bin")
        self.cli("HOLD", "deliver", *self.binding, self.source)
        self.reserved()

    def test_hard_link_store_and_journal(self):
        self.admit()
        alias = self.root / "alias.p30db"
        os.link(self.db, alias)
        self.probed("HOLD")
        alias.unlink()
        os.link(self.source, str(self.db) + "-journal")
        self.probed("HOLD")
        self.assertEqual(self.source.read_bytes(), FIXTURE)

    def test_hash_mismatch(self):
        self.binding[-2] = "0" * 64
        self.admit()
        self.assertEqual(self.probed("HOLD", attempted=True)["reason"], "HASH_MISMATCH")
        self.reserved()

    def test_length_mismatch(self):
        self.binding[-1] = "1"
        self.admit()
        self.assertEqual(self.probed("HOLD", attempted=True)["reason"], "LENGTH_MISMATCH")
        self.reserved()

    def test_bounds_and_empty(self):
        for n in (0, LIMIT, LIMIT + 1):
            data = b"\x00" * n
            self.source.write_bytes(data)
            self.ids[-1] = key()
            self.binding = self.ids + [sha(data), str(min(n, LIMIT))]
            self.admit()
            if n > LIMIT:
                self.cli("HOLD", "deliver", *self.binding, self.source)
                self.blocked_retrieve()
            else:
                self.deliver()
                self.retrieve(data)

    def test_changed_handle_snapshot(self):
        self.admit()
        self.assertEqual(self.probed("HOLD", mode="unstable", attempted=True)["reason"], "FILE_CHANGED")
        self.reserved()

    def test_explicit_rollback(self):
        self.admit()
        self.probed("HOLD", mode="rollback", attempted=True)
        self.reserved()

    def test_corrupt_payload(self):
        self.admit()
        self.deliver()
        with contextlib.closing(sqlite3.connect(self.db)) as db:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE payloads SET data=x'00'")
            db.rollback()
            rowid = db.execute("SELECT rowid FROM payloads").fetchone()[0]
            with db.blobopen("payloads", "data", rowid) as blob:
                blob.write(b"X")
            db.commit()
        self.assertEqual(self.cli("HOLD", "inspect", *self.ids)["reason"], "CONTENT")
        self.blocked_retrieve()
        self.probed("HOLD")

    def test_corrupt_receipt(self):
        self.admit()
        receipt = self.deliver()
        data = self.db.read_bytes()
        checksum = receipt["receipt_sha256"].encode()
        self.assertEqual(data.count(checksum), 1)
        self.db.write_bytes(data.replace(checksum, b"0" * 64))
        self.assertEqual(self.cli("HOLD", "inspect", *self.ids)["reason"], "RECEIPT")
        self.blocked_retrieve()

    def test_corrupt_manifest_and_header(self):
        self.admit()
        with contextlib.closing(sqlite3.connect(self.db)) as db:
            db.execute("UPDATE identity SET manifest='broken'")
            db.commit()
        self.assertEqual(self.probed("HOLD")["reason"], "MANIFEST")
        self.db.write_bytes(b"bad!" * 512)
        self.probed("HOLD")
        self.blocked_retrieve()
        self.assertEqual(self.db.read_bytes(), b"bad!" * 512)


class Results(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.passed = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.passed.append(test._testMethodName)


def run_suite():
    start = time.monotonic()
    report = Results()
    unittest.defaultTestLoader.loadTestsFromTestCase(Integration).run(report)
    record = dict(success=report.wasSuccessful(), tests=report.testsRun, passed=report.passed,
                  failures=[dict(test=str(t), trace=trace) for t, trace in report.failures + report.errors],
                  evidence=EVIDENCE, python=sys.version, executable=sys.executable,
                  windows=str(sys.getwindowsversion()), sqlite=sqlite3.sqlite_version,
                  flags=str(sys.flags), seconds=round(time.monotonic() - start, 3),
                  files={p.name: sha(p.read_bytes()) for p in (ENTRY, Path(__file__))})
    output = json.dumps(record, sort_keys=True)
    print(output, flush=True)
    if len(sys.argv) == 3 and sys.argv[1] == "--report":
        with open(sys.argv[2], "x", encoding="utf-8") as stream:
            stream.write(output + "\n")
    return int(not record["success"])


if __name__ == "__main__":
    if sys.argv[1:2] == ["--child"]:
        sys.exit(child(*sys.argv[2:]))
    sys.exit(run_suite())
