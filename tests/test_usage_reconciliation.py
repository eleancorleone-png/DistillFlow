"""Windows R31/R32 and real campaign DB; synthetic provider traffic only."""
from dataclasses import replace
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from distillflow import FilePersonal, InferenceError, LocalContext, LocalEntry, LocalVersion, manifest_sha256
from distillflow._ollama import digest, wire
from distillflow.deepseek import Budget, DeepSeek
from distillflow.local_inference import _save
from distillflow.usage_reconciliation import reconcile_usage


@unittest.skipUnless(os.name == "nt", "native FILE")
class UsageReconciliation(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory(dir=Path.cwd())))
        files = FilePersonal.initialize(root / "c.p30db", principal_id="op", project_id="p")
        self.pin = files.installation
        src = root / "calc.py"
        src.write_bytes(b"x=1\n")
        token = files.approve_new(src, sha256=digest(src.read_bytes()), length=4)
        entries = (LocalEntry("calc.py", LocalVersion.from_delivery(files.deliver(token))),)
        self.view = self.enterContext(LocalContext.open(
            files, retained_installation=self.pin, entries=entries,
            expected_manifest_sha256=manifest_sha256(self.pin, entries)))
        self.path = root / "test.sqlite3"
        self.budget = Budget.initialize(self.path)
        self.provider = DeepSeek(installation=self.pin, budget=self.budget)
        self.enterContext(patch("distillflow.deepseek._key", return_value="fixture"))
        self.enterContext(patch.object(DeepSeek, "account_balance",
                                       return_value=dict(is_available=True, total_balance="50")))
        self.transport = self.enterContext(patch("distillflow.deepseek._request"))

    def add(self, name, finish="stop", pid=None):
        approval = self.provider.approve_new(self.view, attempt_key=name, public_data=True,
            task="Explain", selection=(("calc.py", 0, 4),))
        if finish == "APPROVED":
            return approval.attempt_id
        self.transport.return_value = wire(dict(
            model="deepseek-flash", id=pid or name, object="chat.completion",
            choices=[dict(index=0, finish_reason=finish, message=dict(role="assistant", content="ok"))],
            usage=dict(prompt_tokens=100, completion_tokens=10, total_tokens=110,
                       prompt_cache_hit_tokens=80, prompt_cache_miss_tokens=20,
                       completion_tokens_details=dict(reasoning_tokens=5))))
        if finish == "UNKNOWN":
            self.transport.side_effect = TimeoutError
        self.provider.generate(approval)
        return approval.attempt_id

    def report(self, *keys):
        return reconcile_usage(self.provider, attempt_ids=keys)

    def test_all_finishes_included_and_read_only(self):
        keys = tuple(self.add(f, f) for f in
                     ("stop", "length", "content_filter", "insufficient_system_resource"))
        before = self.path.read_bytes()
        self.transport.reset_mock()
        result = self.report(*keys)
        self.assertTrue(result["complete"])
        self.assertEqual(result["totals"], dict(input=400, output=40, total=440,
            cached_input=320, uncached_input=80, reasoning=20, safety=None, generate_requests=4))
        self.assertEqual(result["tariff_cny"], dict(peak="0.000492800", off_peak="0.000246400"))
        self.assertIsNone(result["actual_bill_cny"])
        self.assertFalse(result["authorized_dispatch"])
        self.assertEqual(result, self.report(*keys))
        self.assertEqual(self.path.read_bytes(), before)
        self.transport.assert_not_called()

    def test_uncertainty_is_not_zero(self):
        done = self.add("done")
        pending = self.add("p", "APPROVED")
        unknown = self.add("u", "UNKNOWN")
        absent = DeepSeek.attempt_id("missing")
        result = self.report(done, pending, unknown, absent)
        self.assertEqual([a["status"] for a in result["attempts"]],
                         ["COMPLETE", "APPROVED", "UNKNOWN", "MISSING"])
        self.assertEqual(result["known_subtotal"]["total"], 110)
        self.assertIsNone(result["totals"])
        self.assertIsNone(result["tariff_cny"])
        self.assertEqual(result["status"], "HOLD")
        self.assertIsNone(self.report(unknown)["known_subtotal"])
        self.assertTrue(self.report(done)["complete"])

    def test_cross_project_conflict_excludes_all_ambiguous_rows(self):
        a, b, c = self.add("a"), self.add("b", pid="a"), self.add("c")
        other = DeepSeek(budget=self.budget, installation=replace(self.pin, project_id="other"))
        row = self.provider.reconcile(b)
        row["project_sha256"] = other._scope
        with self.budget._db(write=True) as db:
            _save(db, row)
        result = self.report(a, b, c)
        self.assertEqual(result["known_subtotal"]["total"], 110)
        self.assertEqual(result["attempts"][:2], [
            dict(attempt_id=a, status="PROVIDER_ID_CONFLICT"), dict(attempt_id=b, status="MISSING")])
        self.assertNotIn(other._scope, json.dumps(result))
        self.assertFalse(self.report(a)["complete"])
        self.assertIsNone(self.report(a)["known_tariff_cny"])

    def test_attempt_set_must_be_explicit_and_unique(self):
        key = self.add("only")
        for ids in ((), (key, key), ("bad",), [key], (True,)):
            with self.assertRaises(InferenceError):
                reconcile_usage(self.provider, attempt_ids=ids)

    def test_inconsistent_rows_hold_even_if_checksum_recomputed(self):
        key = self.add("x")
        row = self.provider.reconcile(key)
        for changes in ({"priced_cny": dict(row["priced_cny"], actual="0.1")},
                        {"priced_cny": dict(row["priced_cny"], off_peak="0.000000001")},
                        {"usage": dict(row["usage"], total=109)},
                        {"usage": dict(row["usage"], cached_input=10)},
                        {"generate_requests": True}, {"status": "UNKNOWN"}, {"finish": "ok"}):
            with self.budget._db(write=True) as db:
                _save(db, dict(row, **changes))
            with self.assertRaisesRegex(InferenceError, "LEDGER_HOLD"):
                self.report(key)
        with self.budget._db(write=True) as db:
            _save(db, row)
            db.execute("UPDATE attempts SET checksum='bad'")
        with self.assertRaisesRegex(InferenceError, "LEDGER_HOLD"):
            self.report(key)
