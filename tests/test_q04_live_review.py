"""Synthetic controller and E/K/W only; no source qualification or dispatch."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from distillflow.q04_future_authority import FutureAuthority
from distillflow.q04_live_review import review_current_files
from test_q04_future_authority import sha, synthetic_ekw


class LiveReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.db = self.root / "authority.db"
        self.now = 1720000000
        self.store = FutureAuthority.create(
            self.db, release_sha256=sha(b"synthetic-release"),
            manifest_sha256=sha(b"synthetic-manifest"), ttl_seconds=30,
            clock=lambda: self.now)
        self.snap = self.store.snapshot()
        ekw = synthetic_ekw(self.snap["facts"], self.now)
        self.expected = self.root / "expected.json"
        self.observed = self.root / "observed.json"
        self.expected.write_text(json.dumps(ekw["pins"]), encoding="utf-8")
        self.observed.write_text(json.dumps([pin for pin, _ in ekw["originals"]]), encoding="utf-8")
        self.files = {}
        for pin, raw in ekw["originals"]:
            f = self.root / pin["stage"]
            f.write_bytes(raw)
            self.files[pin["stage"]] = f

    def call(self, **override):
        args = dict(authority_path=self.db, registration_sha256=self.store.registration_sha256,
                    clock=lambda: self.now, confirm_current_store=lambda path, pin: True,
                    expected_path=self.expected, observed_path=self.observed,
                    original_paths=self.files)
        p = review_current_files(**(args | override))
        for f in ("accepted", "authorized", "retry", "qualified", "physical_measurement",
                  "continuity_independently_verified"):
            self.assertIs(p[f], False)
        return p

    def test_live_tip_changes_but_originals_never_change(self):
        originals = [self.expected, self.observed, *self.files.values()]
        before = {p: hashlib.sha256(p.read_bytes()).digest() for p in originals}
        self.now += 1
        self.assertEqual(self.call()["status"], "MATCHED_FOR_REVIEW_ONLY")
        self.assertEqual(self.store.snapshot()["cutoff"],self.now)
        self.assertEqual({p:hashlib.sha256(p.read_bytes()).digest() for p in originals},before)

    def test_saved_originals_do_not_resurrect_revoked_grant(self):
        self.assertEqual(self.call()["status"],"MATCHED_FOR_REVIEW_ONLY")
        self.store.revoke()
        self.assertEqual(self.call()["status"],"HOLD")

    def test_missing_source_denial_leaves_store_untouched(self):
        before=self.db.read_bytes()
        self.files["W.observe"].unlink()
        self.now += 1
        self.assertEqual(self.call()["reason"],"MISSING_OR_INVALID_EKW_INPUT")
        self.assertEqual(self.db.read_bytes(),before)

    def test_unproven_restoration_does_not_touch_store(self):
        before=self.db.read_bytes()
        self.now += 1
        self.assertEqual(self.call(confirm_current_store=lambda *_: False)["reason"],
                         "CONTROLLER_CONTINUITY_UNPROVEN")
        self.assertEqual(self.db.read_bytes(),before)

    def test_deleted_store_never_recreated(self):
        self.db.unlink()
        self.assertEqual(self.call()["reason"],"CONTROLLER_UNAVAILABLE")
        self.assertFalse(self.db.exists())

    def test_cutoff_comes_from_live_controller_not_old_bundle(self):
        self.now += 30
        self.assertEqual(self.call()["status"],"HOLD")

    def test_wrong_registration_stops_review(self):
        self.assertEqual(self.call(registration_sha256="0"*64)["reason"],"CONTROLLER_UNAVAILABLE")

    def test_malformed_direct_inputs_hold(self):
        for override in (dict(original_paths=None), dict(expected_path=object()),
                         dict(authority_path=object())):
            with self.subTest(override=override):
                self.assertEqual(self.call(**override)["status"], "HOLD")

    def test_throwing_continuity_callback_holds_before_authority_access(self):
        def fail(*_):
            raise RuntimeError("synthetic continuity provider unavailable")
        before = self.db.read_bytes()
        self.now += 1
        self.assertEqual(self.call(confirm_current_store=fail)["reason"],
                         "CONTROLLER_CONTINUITY_UNPROVEN")
        self.assertEqual(self.db.read_bytes(), before)
