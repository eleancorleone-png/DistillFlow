"""Synthetic only; tests the exact file CLI with the fixed product verifier."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from distillflow.q04_future_authority import FutureAuthority
from test_q04_future_authority import synthetic_ekw, sha


class ReviewCLITests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.cut = 1720000000
        self.db = self.root / "authority.db"
        store = FutureAuthority.create(
            self.db, release_sha256=sha(b"lab-release"),
            manifest_sha256=sha(b"lab-manifest"), ttl_seconds=30, clock=lambda:self.cut)
        snap = store.snapshot()
        ekw = synthetic_ekw(snap["facts"], self.cut)
        records = list(snap["originals"][:2]) + ekw["originals"] + [snap["originals"][2]]
        pins = list(snap["bindings"][:2]) + ekw["pins"] + [snap["bindings"][2]]
        self.expected = self.root / "expected.json"
        self.observed = self.root / "observed.json"
        self.expected.write_text(json.dumps(dict(snap["facts"], bindings=pins)), encoding="utf-8")
        self.observed.write_text(json.dumps([p for p, _ in records]), encoding="utf-8")
        self.args = ["--expected", str(self.expected), "--observed", str(self.observed)]
        for opt, (_, raw) in zip(("enrollment","grant","terminal","seal","observe","tip"), records):
            f = self.root / opt
            f.write_bytes(raw)
            self.args += ["--"+opt, str(f)]

    def run_entry(self, cutoff=None, status="HOLD"):
        paths = set(self.root.iterdir())
        before = {p: hashlib.sha256(p.read_bytes()).digest() for p in paths if p.is_file()}
        p = subprocess.run([sys.executable,"-m","distillflow.q04_review_cli",
                            "--cutoff",str(self.cut if cutoff is None else cutoff),*self.args],
                           check=False,capture_output=True,text=True,timeout=10)
        self.assertEqual(p.stderr, "")
        self.assertEqual(p.returncode, 2 if status=="HOLD" else 0, p.stdout)
        out = json.loads(p.stdout)
        self.assertEqual(out["status"], status)
        for name in ("authorized","retry","qualified","accepted","physical_measurement"):
            self.assertIs(out[name], False)
        self.assertEqual(set(self.root.iterdir()), paths)
        self.assertEqual({f:hashlib.sha256(f.read_bytes()).digest() for f in before},before)
        return out

    def test_synthetic_exact_originals_and_separate_manifests(self):
        out = self.run_entry(status="MATCHED_FOR_REVIEW_ONLY")
        self.assertEqual(out["terminal_outcome"],"COMPLETED")

    def test_different_asserted_cut_holds(self):
        self.run_entry(cutoff=self.cut+1)

    def test_old_bundle_at_old_cut_is_not_freshness_proof(self):
        out = self.run_entry(status="MATCHED_FOR_REVIEW_ONLY")
        self.assertIs(out["freshness_independently_verified"], False)
        self.assertEqual(out["review_scope"], "OFFLINE_COMPARISON_AT_ASSERTED_CUT")

    def test_changed_raw_record_holds(self):
        p = self.root / "terminal"
        p.write_bytes(p.read_bytes() + b" ")
        self.run_entry()

    def test_missing_record_holds_without_disclosing_path(self):
        (self.root/"observe").unlink()
        self.assertEqual(self.run_entry()["reason"],"MISSING_OR_INVALID_REVIEW_INPUT")

    def test_duplicate_manifest_field_holds(self):
        t = self.expected.read_text(encoding="utf-8")
        self.expected.write_text(t[:-1]+',"project":"duplicate"}',encoding="utf-8")
        self.assertEqual(self.run_entry()["reason"],"MISSING_OR_INVALID_REVIEW_INPUT")

    def test_substituted_observer_binding_holds(self):
        rows=json.loads(self.observed.read_text(encoding="utf-8"))
        rows[4]["sha256"] = "0"*64
        self.observed.write_text(json.dumps(rows),encoding="utf-8")
        self.run_entry()

    def test_oversized_original_holds(self):
        (self.root/"seal").write_bytes(b"0"*16385)
        self.assertEqual(self.run_entry()["reason"],"MISSING_OR_INVALID_REVIEW_INPUT")

    def test_symlink_original_holds(self):
        p=self.root/"terminal"
        target=self.root/"real-terminal"
        p.rename(target)
        p.symlink_to(target)
        self.assertEqual(self.run_entry()["reason"],"MISSING_OR_INVALID_REVIEW_INPUT")
