"""Native FILE + R35/R38 + actual SDK entry; fake transport only."""
from dataclasses import asdict
from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch

from distillflow import FileMode, FilePersonal, LocalEntry, LocalVersion, manifest_sha256
from distillflow._ollama import digest, wire
from distillflow.cross_turn import CrossTurn, LocalTurnAuthority
from distillflow.deepseek import Budget, DeepSeek
from distillflow.turn_reuse import Hold, Scope, TurnStore
from distillflow.turn_sources import LazyTurnSources


@unittest.skipUnless(os.name == "nt", "Native FILE")
class CrossTurnTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=Path.cwd(), prefix="ct-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.opts = dict(principal_id="operator", project_id="test-turns")
        self.f = FilePersonal.initialize(self.root / "test.p30db", **self.opts)
        self.pin = self.f.installation
        self.scope = Scope(self.pin.project, "task-1", "deepseek:deepseek-flash", "epoch-1")
        self.authority = LocalTurnAuthority()
        self.db = self.root / "turn.sqlite3"
        self.provider = DeepSeek(budget=Budget.initialize(self.root / "campaign.sqlite3"),
                                 installation=self.pin)
        self.app = self.entry("app.py", b"from fee import PRICE\ndef solve(q):\n    return PRICE*q\n")
        self.fee = self.entry("fee.py", b"PRICE = 50\n")
        self.notes = self.entry("notes.py", b"NOTE = 'not part of this task'\n")
        self.transport = []

    def entry(self, name, raw):
        path = self.root / name
        path.write_bytes(raw)
        grant = self.f.approve_new(path, sha256=digest(raw), length=len(raw))
        return LocalEntry(name, LocalVersion.from_delivery(self.f.deliver(grant)))

    def session(self, entries=None, *, scope=None, update=True, store=True, live=False):
        entries = (self.app, self.fee, self.notes) if entries is None else entries
        scope = self.scope if scope is None else scope
        retained = FilePersonal(self.pin, mode=FileMode.RECOVERY, **self.opts)
        token = manifest_sha256(self.pin, entries)
        labels = tuple(x.label for x in entries)
        if update:
            self.authority.set_current(scope, token, read=labels, public_send=labels)
        source = LazyTurnSources(retained, retained_installation=self.pin,
                                 entries=entries, expected_manifest_sha256=token)
        product = CrossTurn(TurnStore(self.db) if store else None, source, scope,
                            self.authority, source_root=self.root if live else None)
        return product, labels

    @staticmethod
    def plan(session, strategy="selected", required=()):
        p, labels = session
        return p.prepare(task="Return JSON for solve(3).", allowed=labels,
                         roots=(("app.py", "solve"),), required=required, strategy=strategy)

    def fake(self, path, body=None):
        if path == "/user/balance":
            return wire(dict(is_available=True, balance_infos=[dict(currency="CNY",
                   total_balance="50", granted_balance="0", topped_up_balance="50")]))
        self.assertEqual(path, "/chat/completions")
        self.transport.append(body)
        return wire(dict(object="chat.completion", model="deepseek-flash",
            id="r39-fixture", choices=[dict(index=0, finish_reason="stop",
             message=dict(role="assistant", content='{"total":150}'))],
            usage=dict(prompt_tokens=21, completion_tokens=10, total_tokens=31,
                       prompt_cache_hit_tokens=0, prompt_cache_miss_tokens=21)))

    def test_reopen_exact_reuse_and_same_length_new_version(self):
        first_session = self.session()
        old = self.plan(first_session)
        first = old.preview
        self.assertEqual(first.custody_reads, 3)
        reopened = self.plan(self.session()).preview
        self.assertEqual(reopened.custody_reads, 0)
        self.assertEqual(reopened.reused_bytes, first.loaded_bytes)
        self.assertEqual(reopened.request_sha256, first.request_sha256)
        fee = self.entry("fee.py", b"PRICE = 70\n")
        next_ = self.plan(self.session((self.app, fee, self.notes))).preview
        self.assertEqual((next_.custody_reads,next_.custody_bytes,next_.loaded_bytes), (1,11,11))
        self.assertNotEqual(next_.request_sha256, first.request_sha256)
        with self.assertRaisesRegex(Hold, "CURRENT_READ"):
            self.plan(first_session)
        with self.assertRaisesRegex(Hold, "CURRENT_SEND"):
            old.send(self.provider,attempt_key="retired",public_data=True,
                     expected_request_sha256=old.preview.request_sha256)
        with self.assertRaisesRegex(Hold, "RETIRED"):
            self.session()

    def test_full_wire_is_unchanged_but_selected_smaller(self):
        a = self.plan(self.session(store=False), "full").preview
        b = self.plan(self.session(), "full").preview
        c = self.plan(self.session()).preview
        self.assertEqual(a.request_sha256,b.request_sha256)
        self.assertEqual(c.custody_reads, 0)
        self.assertLess(c.request_bytes, b.request_bytes)
        self.assertIsNone(c.fallback_reason)
        const = self.entry("newdep.py", b"VALUE = 4\n")
        changed = self.entry("fee.py", b"from newdep import VALUE\nPRICE = 70\ndef value():\n    return VALUE\n")
        fresh = Scope(self.pin.project, self.scope.task, self.scope.recipient, "epoch-2")
        prepared = self.plan(self.session((self.app, changed, self.notes, const), scope=fresh))
        self.assertIn(b"VALUE = 4",prepared._view.read("newdep.py",offset=0,length=10)["data"])
        self.assertIn("newdep.py", [x[0] for x in prepared._selection])
        self.assertNotIn("notes.py", [x[0] for x in prepared._selection])

    def test_revoke_manifest_change_and_unknown_not_reused(self):
        prepared = self.plan(self.session())
        self.authority.revoke()
        with self.assertRaises(Hold):
            self.plan(self.session(update=False))
        with self.assertRaises(Hold):
            self.authority.set_current(self.scope, "old", read=("app.py",))
        with self.assertRaises(Hold):
            prepared.send(self.provider, attempt_key="no-send", public_data=True,
                          expected_request_sha256=prepared.preview.request_sha256)
        with self.assertRaisesRegex(Hold, "EVIDENCE_READ"):
            prepared.reconcile_context(self.provider, attempt_id="not-read")
        fresh = Scope(self.pin.project, "different-task", self.scope.recipient, "new")
        self.assertEqual(self.plan(self.session(scope=fresh)).preview.reused_bytes, 0)

    def test_live_checkout_drift_refuses_prepare_and_dispatch(self):
        good, labels = self.session(live=True)
        prepared = self.plan((good, labels))
        self.assertEqual(prepared.preview.live_source_state, "POINT_IN_TIME_MATCH")
        (self.root/"fee.py").write_bytes(b"PRICE = 99\n")
        with self.assertRaisesRegex(Hold,"LIVE_SOURCE"):
            self.plan((good,labels))
        with self.assertRaisesRegex(Hold,"LIVE_SOURCE"):
            prepared.send(self.provider, attempt_key="no-send", public_data=True,
                          expected_request_sha256=prepared.preview.request_sha256)
        (self.root/"fee.py").rename(self.root/"moved.py")
        with self.assertRaisesRegex(Hold,"LIVE_SOURCE"):
            self.plan((good,labels))

    def test_wrong_recipient_refuses_before_custody_or_ledger(self):
        other = Scope(self.pin.project, self.scope.task, "deepseek:another-model", "epoch-x")
        p, labels = self.session(scope=other)
        before = p._source.custody_reads
        with self.assertRaisesRegex(Hold, "RECIPIENT_MODEL_SCOPE"):
            self.plan((p, labels))
        self.assertEqual(p._source.custody_reads, before)
        self.assertFalse(self.db.exists())


    def test_duplicate_provider_receipt_holds_after_reopen_without_retry(self):
        prepared = self.plan(self.session())
        with patch("distillflow.deepseek._request", side_effect=self.fake) as network, patch(
                "distillflow.deepseek._key", return_value="fixture") as credential:
            def send(key):
                return prepared.send(self.provider, attempt_key=key, public_data=True,
                    expected_request_sha256=prepared.preview.request_sha256)["receipt"]
            first = send("first")
            attempt = first["attempt_id"]
            clean = prepared.reconcile_context(self.provider, attempt_id=attempt)
            self.assertTrue(clean["complete"])
            second = send("second")
            self.assertNotEqual(attempt, second["attempt_id"])
            self.assertEqual(first["provider_id_sha256"], second["provider_id_sha256"])
            ledger = self.root / "campaign.sqlite3"
            before = ledger.read_bytes()
            network.reset_mock()
            credential.reset_mock()
            reopened = DeepSeek(budget=Budget.open(ledger), installation=self.pin)
            replay = self.plan(self.session())
            for pin in (None, first):
                report = replay.reconcile_context(reopened, attempt_id=attempt, expected_receipt=pin)
                self.assertFalse(report["complete"])
                self.assertTrue(report["context_evidence_complete"])
                self.assertEqual(report["status"], "HOLD_USAGE_RECONCILIATION")
                self.assertFalse(report["usage_receipt_binding"])
                self.assertFalse(report["authorized_dispatch"])
                evidence = report["usage_evidence"]
                self.assertIsNone(evidence["totals"])
                self.assertEqual(evidence["attempts"][0]["status"], "PROVIDER_ID_CONFLICT")
            self.assertTrue(clean["usage_receipt_binding"])
            self.assertEqual(clean["usage_evidence"]["totals"]["total"], 31)
            network.assert_not_called()
            credential.assert_not_called()
            self.assertEqual(ledger.read_bytes(), before)


    def test_complete_campaign_read_with_different_receipt_redacts_counters(self):
        from distillflow.usage_reconciliation import reconcile_usage
        prepared = self.plan(self.session())
        with patch("distillflow.deepseek._request", side_effect=self.fake), patch(
                "distillflow.deepseek._key", return_value="fixture"):
            first = prepared.send(self.provider, attempt_key="other-read", public_data=True,
                expected_request_sha256=prepared.preview.request_sha256)["receipt"]
        attempt = first["attempt_id"]
        inconsistent = reconcile_usage(self.provider, attempt_ids=(attempt,))
        for field, wrong in (("result_sha256", "0" * 64),
                             ("tariff_cny", {"peak": "0", "off_peak": "0"})):
            with self.subTest(field=field):
                candidate = dict(inconsistent, attempts=[dict(inconsistent["attempts"][0], **{field: wrong})])
                with patch("distillflow.context_evidence.reconcile_usage", return_value=candidate), patch(
                        "distillflow.deepseek._request", side_effect=AssertionError("no transport")) as network:
                    result = prepared.reconcile_context(self.provider, attempt_id=attempt)
                self.assertTrue(result["context_evidence_complete"])
                self.assertFalse(result["complete"])
                self.assertFalse(result["usage_receipt_binding"])
                self.assertEqual(result["usage_evidence"]["reason"], "USAGE_RECEIPT_MISMATCH")
                self.assertIsNone(result["usage_evidence"]["totals"])
                self.assertNotIn("attempts", result["usage_evidence"])
                network.assert_not_called()

    def test_reconstructed_model_and_limit_must_match_report_metadata(self):
        prepared = self.plan(self.session())
        with patch("distillflow.deepseek._request", side_effect=self.fake), patch(
                "distillflow.deepseek._key", return_value="fixture"):
            original = prepared.send(self.provider, attempt_key="settings-drift", public_data=True,
                expected_request_sha256=prepared.preview.request_sha256)["receipt"]
        for key, changed in (("model", "deepseek-pro"), ("max_tokens", original["max_tokens"] + 1)):
            with self.subTest(key=key), patch.object(DeepSeek, "reconcile",
                    return_value=dict(original, **{key: changed})), patch(
                    "distillflow.context_evidence.reconcile_usage") as ledger:
                result = prepared.reconcile_context(self.provider, attempt_id=original["attempt_id"])
                self.assertTrue(result["context_evidence_complete"])
                self.assertFalse(result["complete"])
                self.assertEqual(result["usage_evidence"]["reason"], "RECONSTRUCTED_SETTINGS_MISMATCH")
                self.assertIsNone(result["usage_evidence"]["totals"])
                ledger.assert_not_called()

    def test_valid_authority_binds_exact_wire_to_r38_after_dispatch(self):
        prepared = self.plan(self.session())
        with patch("distillflow.deepseek._request", side_effect=self.fake), patch(
                "distillflow.deepseek._key", return_value="not-a-live-secret"):
            with self.assertRaisesRegex(Hold,"EXACT"):
                prepared.send(self.provider, attempt_key="warm", public_data=True,
                              expected_request_sha256="0"*64)
            result = prepared.send(self.provider, attempt_key="warm", public_data=True,
                                   expected_request_sha256=prepared.preview.request_sha256)
            receipt = result["receipt"]
            trace = prepared.reconcile_context(self.provider, attempt_id=receipt["attempt_id"],
                                               expected_receipt=receipt)
        self.assertEqual(len(self.transport), 1)
        self.assertEqual(digest(self.transport[0]), prepared.preview.request_sha256)
        self.assertTrue(trace["complete"])
        self.assertTrue(all(k not in asdict(prepared.preview) for k in ("cost","physical_io")))

