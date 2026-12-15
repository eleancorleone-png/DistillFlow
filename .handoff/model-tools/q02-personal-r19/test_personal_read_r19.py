"""Original Windows fixture, no production files or sessions."""
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from time import monotonic_ns
import unittest
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent))
from personal_read_r19 import (MARKER, NativeRead, Plan, PROFILE, RECORD_LIMIT,
                               digest, inspect_isolated, run_isolated)

DATA = bytes(range(256)) * 16
OFFSET, REQUEST = 3072, 8192
EXPECTED = DATA[OFFSET:OFFSET+REQUEST]
HERE = Path(__file__).resolve()


def child(args, test_scope):
    child_meta = Path(test_scope)
    box = child_meta.parent
    p = Plan(**json.loads(child_meta.read_bytes()))
    if args == "inspect":
        value = inspect_isolated(box, p, len(EXPECTED), digest(EXPECTED))
    else:
        def cut(at):
            if at == args:
                os._exit(73)
        value = run_isolated(box, p, test_cut=cut)
    print(json.dumps(value, sort_keys=True))


class Cases(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(prefix="r19-app-read-")
        self.addCleanup(t.cleanup)
        self.box = Path(t.name)
        self.path = self.box / MARKER
        self.path.write_bytes(DATA)
        with NativeRead(self.path) as s:
            object_id = s.identity()
        self.p = Plan(uuid4().hex, object_id, OFFSET, REQUEST,
                      REQUEST + 2 * RECORD_LIMIT, monotonic_ns() + 9_900_000_000)
        self.scope = self.box / self.p.nonce

    def validate(self, value, state):
        self.assertEqual(value["status"], state)
        for k in ("accepted", "dispatch_production", "authority", "etw_started", "retry"):
            self.assertIs(value[k], False)
        self.assertIs(value["synthetic"], True)
        self.assertEqual(value["profile"], PROFILE)

    def run_child(self, mode):
        meta = self.box / "test-plan.json"
        meta.write_text(json.dumps(asdict(self.p)), encoding="ascii")
        return subprocess.run([sys.executable, "-B", "-I", "-S", str(HERE), "--fixture-child", mode, str(meta)],
                              capture_output=True, text=True, timeout=15, check=False)

    def witness(self):
        res = self.run_child("inspect")
        self.assertEqual(res.returncode, 0, res.stderr)
        return json.loads(res.stdout)

    def crash_at(self, stage, has_match=False):
        r = self.run_child(stage)
        self.assertEqual(r.returncode, 73, r.stderr)
        self.assertTrue(self.scope.is_dir())
        self.validate(self.witness(), "MATCHED_ISOLATED_ONLY" if has_match else "HOLD_UNVERIFIED_TERMINAL")
        self.validate(run_isolated(self.box, self.p), "HOLD_EXISTS_OR_INACCESSIBLE")

    def test_native_short_and_out_of_process_comparison(self):
        r = self.run_child("nothing")
        self.assertEqual(r.returncode, 0, r.stderr)
        v = json.loads(r.stdout)
        self.validate(v, "HELD_CANDIDATE_TERMINAL")
        self.assertEqual(v["returned"], 1024)
        self.assertEqual(v["bytes_sha256"], digest(EXPECTED))
        self.assertEqual({p.name for p in self.scope.iterdir()}, {"intent.json", "terminal.json"})
        self.assertLessEqual(sum(p.stat().st_size for p in self.scope.iterdir()), 2 * RECORD_LIMIT)
        self.assertNotIn(EXPECTED, (self.scope/"terminal.json").read_bytes())
        self.validate(self.witness(), "MATCHED_ISOLATED_ONLY")

    def test_budget_rejects_before_reservation(self):
        value = run_isolated(self.box, replace(self.p, ceiling=self.p.ceiling-1))
        self.validate(value, "HOLD_BEFORE_INTENT")
        self.assertEqual(value["reason"], "PAYLOAD_BUDGET")
        self.assertFalse(self.scope.exists())

    def test_expired_before_reservation(self):
        v = run_isolated(self.box, replace(self.p, until_ns=monotonic_ns()-1))
        self.validate(v, "HOLD_BEFORE_INTENT")
        self.assertFalse(self.scope.exists())

    def test_bad_types(self):
        for p in (replace(self.p, requested=True), replace(self.p, offset=-1),
                  replace(self.p, nonce="../another"), replace(self.p, requested=8193)):
            self.validate(run_isolated(self.box, p), "HOLD_BEFORE_INTENT")
        self.assertFalse(self.scope.exists())

    def test_same_bytes_wrong_file_id(self):
        other = self.box / "new.bin"
        other.write_bytes(DATA)
        other.replace(self.path)
        v = run_isolated(self.box, self.p)
        self.validate(v, "HOLD_RECONCILE_ONLY")
        self.assertEqual(v["reason"], "OBJECT_DRIFT")
        self.assertFalse((self.scope/"terminal.json").exists())

    def test_disagreeing_witness(self):
        self.validate(run_isolated(self.box, self.p), "HELD_CANDIDATE_TERMINAL")
        self.validate(inspect_isolated(self.box, self.p, REQUEST, digest(EXPECTED)), "HOLD_UNVERIFIED_TERMINAL")
        self.validate(inspect_isolated(self.box, self.p, len(EXPECTED), digest(b"bad")), "HOLD_UNVERIFIED_TERMINAL")

    def test_torn_receipt_defers_and_no_retry(self):
        self.validate(run_isolated(self.box, self.p), "HELD_CANDIDATE_TERMINAL")
        (self.scope/"terminal.json").write_bytes(b'{"returned":1024')
        self.validate(self.witness(), "HOLD_UNVERIFIED_TERMINAL")
        self.validate(run_isolated(self.box, self.p), "HOLD_EXISTS_OR_INACCESSIBLE")

    def test_oversize_receipt_refused(self):
        self.validate(run_isolated(self.box, self.p), "HELD_CANDIDATE_TERMINAL")
        (self.scope/"terminal.json").write_bytes(b"x"*(RECORD_LIMIT+1))
        self.validate(self.witness(), "HOLD_UNVERIFIED_TERMINAL")

    def test_canonical_prefix_after_short_record_read_holds(self):
        self.validate(run_isolated(self.box, self.p), "HELD_CANDIDATE_TERMINAL")
        leaf = self.scope / "terminal.json"
        exact = leaf.read_bytes()
        leaf.write_bytes(exact + b" ")
        open_original = Path.open

        class ReadAdapter:
            def __init__(self, fd):
                self.fd = fd

            def __enter__(self):
                self.fd.__enter__()
                return self

            def __exit__(self, *args):
                return self.fd.__exit__(*args)

            def fileno(self):
                return self.fd.fileno()

            def read(self, n):
                return self.fd.read(n)[:-1]  # simulate short read of canonical prefix only

        def open_injected(path, *args, **kwargs):
            fd = open_original(path, *args, **kwargs)
            return ReadAdapter(fd) if path == leaf else fd

        with patch.object(Path, "open", open_injected):
            self.validate(inspect_isolated(self.box, self.p, len(EXPECTED), digest(EXPECTED)),
                          "HOLD_UNVERIFIED_TERMINAL")

    def test_process_exit_after_empty_reservation(self):
        self.crash_at("reserved")

    def test_process_exit_after_intent(self):
        self.crash_at("intent")

    def test_process_exit_after_read_before_terminal(self):
        self.crash_at("after_read")

    def test_terminal_survives_lost_reply_not_replayed(self):
        self.crash_at("terminal", has_match=True)


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--fixture-child":
        child(sys.argv[2], sys.argv[3])
    else:
        if sys.platform != "win32":
            raise SystemExit("original Windows fixture only")
        runner = unittest.TextTestRunner()
        result = runner.run(unittest.defaultTestLoader.loadTestsFromTestCase(Cases))
        if not result.wasSuccessful() or result.skipped or result.testsRun != 13:
            raise SystemExit(1)
        print(json.dumps({"status":"passed_original_native_isolated_only", "cases":13,
                          "production":False,"etw_started":False,"accepted":False,"qualified":False,
                          "synthetic":True, "windows_readfile_fixture":True, "original_Q02_validated":False,
                          "sample_requested":REQUEST,"sample_returned":len(EXPECTED),
                          "logical_envelope":REQUEST+2*RECORD_LIMIT,"records_max":2,
                          "replay_unknown":False,"clock_hard_preemption_proven":False}, sort_keys=True))
