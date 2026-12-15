"""Real R31/R32 and budget ledger. No credentials or network needed."""
from dataclasses import replace
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from distillflow import (FilePersonal, InferenceError, LocalContext, LocalEntry,
                         LocalVersion, manifest_sha256)
from distillflow._ollama import digest, wire
from distillflow.code_edit import CodeEdit
from distillflow.deepseek import Budget, DeepSeek


SOURCE = b"from tax import fee\r\n\r\ndef price(x):\r\n    return x - fee(x)\r\n\r\nLIMIT = 9\r\n"
CATALOG = {"cart.py": SOURCE, "tax.py": b"def fee(x): return x // 10\n",
           "notes.py": b'TITLE = "art"\n'}
TASK = dict(task="Add the fee to the subtotal.", allowed=tuple(CATALOG),
            target="cart.py", symbol="price")


@unittest.skipUnless(os.name == "nt", "Native FILE and budget")
class EditWorkflow(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=Path.cwd(), prefix="edit-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.view = self.open_view(CATALOG)
        self.budget = Budget.initialize(self.root / "budget.sqlite3")
        self.sdk = DeepSeek(installation=self.view._installation, budget=self.budget)
        self.editor = CodeEdit(self.view, provider=self.sdk)
        self.sent = []
        self.finish = "stop"
        self.answer = json.dumps({"before": "x - fee(x)", "after": "x + fee(x)"})
        self.enterContext(patch("distillflow.deepseek.HTTPSConnection",
                                side_effect=AssertionError("offline only")))
        self.enterContext(patch("distillflow.deepseek._key", return_value="dry-only"))
        self.enterContext(patch("distillflow.deepseek._request", side_effect=self.transport))

    def open_view(self, catalog, name="primary"):
        files = FilePersonal.initialize(self.root / (name + ".p30db"),
                                        principal_id="dev", project_id=name)
        entries = []
        for label, content in catalog.items():
            path = self.root / (name + label)
            path.write_bytes(content)
            grant = files.approve_new(path, sha256=digest(content), length=len(content))
            entries.append(LocalEntry(label, LocalVersion.from_delivery(files.deliver(grant))))
        entries = tuple(entries)
        pin = files.installation
        view = LocalContext.open(files, retained_installation=pin, entries=entries,
                                 expected_manifest_sha256=manifest_sha256(pin, entries))
        self.addCleanup(view.close)
        return view

    def transport(self, path, body=None):
        if path == "/user/balance":
            return wire(dict(is_available=True, balance_infos=[dict(
                total_balance="50", currency="CNY", granted_balance="0", topped_up_balance="50")]))
        self.assertEqual(path, "/chat/completions")
        self.sent.append(body)
        if self.answer is None:
            raise TimeoutError()
        inp = 10000 if "notes.py" in body.decode() else 100
        return wire(dict(model="deepseek-flash", id="offline-" + str(len(self.sent)),
                         object="chat.completion", choices=[dict(
                             index=0, finish_reason=self.finish, message=dict(
                                 role="assistant", content=self.answer))],
                         usage=dict(prompt_tokens=inp, completion_tokens=10, total_tokens=inp+10,
                                    prompt_cache_hit_tokens=0, prompt_cache_miss_tokens=inp)))

    def approve(self, plan, key="edit", **kwargs):
        args = dict(public_data=True, attempt_key=key,
                    expected_request_sha256=self.editor.preview(plan).request_sha256)
        return self.editor.approve_new(plan, **{**args, **kwargs})

    def test_preview_to_review_only_with_exact_payload_and_bound_snapshot(self):
        plan = self.editor.prepare(**TASK, context="candidate")
        preview = self.editor.preview(plan)
        self.assertEqual([s[0] for s in plan.selection], ["cart.py", "tax.py"])
        self.assertNotIn(b"notes.py", preview.payload)
        self.assertEqual(preview.request_sha256, digest(preview.payload))
        approved = self.approve(plan)
        self.assertFalse(self.sent)
        self.assertEqual(DeepSeek.attempt_id("edit"), approved.attempt_id)
        with self.assertRaises(InferenceError):
            DeepSeek.attempt_id("edit!")
        result = self.editor.generate(approved)
        self.assertEqual(self.sent, [preview.payload])
        self.assertEqual(result.source_sha256, digest(SOURCE))
        self.assertEqual(result.status, "PROPOSAL_READY")
        self.assertEqual(result.reason, "SEMANTIC_REVIEW_REQUIRED")
        self.assertEqual(result.proposed_bytes, SOURCE.replace(b"x -", b"x +"))
        self.assertEqual(result.proposed_sha256, digest(result.proposed_bytes))
        self.assertEqual(result.receipt["settings_sha256"], preview.settings_sha256)
        self.assertIn("+    return x + fee(x)", result.diff)
        self.assertEqual((self.root / "primarycart.py").read_bytes(), SOURCE)
        with self.assertRaises(InferenceError):
            self.editor.generate(approved)
        with self.assertRaisesRegex(InferenceError, "ATTEMPT_EXISTS"):
            self.approve(plan)
        self.assertEqual(len(self.sent), 1)

    def test_line_ending_only_edit_has_visible_diff(self):
        source = b"def price(x):\r\n    value = x\r\n    return value\r\n"
        view = self.open_view(dict(CATALOG, **{"cart.py": source}), "lineends")
        self.editor = CodeEdit(view, provider=DeepSeek(installation=view._installation,
                                                       budget=self.budget))
        plan = self.editor.prepare(**TASK)
        self.answer = json.dumps(dict(before="value = x\r\n    return value",
                                      after="value = x\n    return value"))
        result = self.editor.generate(self.approve(plan))
        self.assertEqual(result.status, "PROPOSAL_READY")
        self.assertEqual(result.proposed_bytes, source.replace(b"value = x\r\n", b"value = x\n"))
        self.assertIn(r"-    value = x\r", result.diff)
        self.assertIn("\n+    value = x\n", result.diff)
        self.assertNotIn("\r", result.diff)

    def test_review_diff_escapes_raw_terminal_controls_but_preserves_bytes(self):
        plan = self.editor.prepare(**TASK)
        before = "x - fee(x)"
        after = "x2 = x\r\n    # " + "\x1b[31m\u202e\u2028" + r" \x1b" + "\r\n    return x2"
        self.answer = json.dumps(dict(before="return " + before, after=after))
        result = self.editor.generate(self.approve(plan))
        self.assertEqual(result.status, "PROPOSAL_READY")
        self.assertEqual(result.proposed_bytes, SOURCE.replace(("return " + before).encode(),
                                                               after.encode()))
        self.assertIn(r"\x1b[31m\u202e\u2028 \\x1b", result.diff)
        for risk in "\x1b\u202e\u2028":
            self.assertNotIn(risk, result.diff)

    def test_scope_approval_and_preview_change(self):
        plan = self.editor.prepare(**TASK)
        other = self.open_view(CATALOG, "other")
        with self.assertRaises(InferenceError):
            CodeEdit(other, provider=self.sdk)
        for changes in ({"public_data": 1}, {"thinking": False}, {"max_tokens": 500},
                        {"expected_request_sha256": "c"*64}):
            with self.subTest(changes=changes), self.assertRaises(InferenceError):
                self.approve(plan, **changes)
        with self.assertRaises(InferenceError):
            self.editor.preview(replace(plan, symbol="fee"))
        with self.assertRaises(InferenceError):
            CodeEdit(other).preview(plan)
        with self.assertRaises(ValueError):
            self.editor.prepare(**dict(TASK, target="missing.py", allowed=("missing.py",)))
        held = self.approve(plan)
        self.view.close()
        with self.assertRaises(ValueError):
            self.editor.generate(held)
        self.assertFalse(self.sent)

    def test_review_rejects_ambiguous_malformed_out_of_scope_uncompilable(self):
        plan = self.editor.prepare(**TASK)
        for i, pair in enumerate([
                ("x", "y"), ("return x - fee(x)", "break"),
                ("x - fee(x)", "x + fee(x)\nINJECTED = 1"),
                ("x - fee(x)", "x + fee(x)\n# outside the function"),
                ("LIMIT = 9", "LIMIT = 10"), ("price(x)", "price(x,y)"),
                ("x - fee(x)", "x - fee(x)"), ("x - fee(x)", "x + " + "1" * 8192),
                ("x - fee(x)", ""), ("not present", "something"),
                '{"before":"x - fee(x)","before":"x - fee(x)","after":"0"}',
                '{"before":"x - fee(x)","after":"0","path":"other"}', "not json"]):
            with self.subTest(case=i):
                self.answer = pair if isinstance(pair, str) else json.dumps(
                    dict(before=pair[0], after=pair[1]))
                result = self.editor.generate(self.approve(plan, key=f"bad-{i}"))
                self.assertEqual((result.status, result.receipt["status"]), ("REJECTED", "COMPLETE"))
                self.assertIsNone(result.proposed_bytes)

    def test_advised_quality_fallback_and_reconciled_settings(self):
        original = self.editor.prepare(**TASK, context="original")
        candidate = self.editor.prepare(**TASK, context="candidate")
        a = self.editor.generate(self.approve(original, "left"))
        b = self.editor.generate(self.approve(candidate, "right"))
        feedback = dict(original=a.receipt, optimized=b.receipt, quality=(True, False),
                        settings_sha256=a.receipt["settings_sha256"])
        self.assertEqual(self.editor.prepare(**TASK, feedback=feedback).selection,
                         original.selection)
        feedback.update(quality=(True, True))
        plan = self.editor.prepare(**TASK, feedback=feedback)
        self.assertEqual(plan.selection, candidate.selection)
        with self.assertRaisesRegex(InferenceError, "SETTINGS_CHANGED"):
            self.editor.preview(plan, thinking=False)
        b.receipt["timing"] = {}
        with self.assertRaisesRegex(InferenceError, "RECEIPT_MISMATCH"):
            self.editor.prepare(**TASK, feedback=feedback)
        self.assertEqual(len(self.sent), 2)

    def test_unsupported_target_fails_before_dispatch(self):
        for i, source in enumerate((b"@deco\ndef price(x): return x\n",
                                    b"def price(x): return x\n" * 2, b"def other(): pass")):
            view = self.open_view(dict(CATALOG, **{"cart.py": source}), f"unsupported{i}")
            with self.assertRaises(ValueError):
                CodeEdit(view).prepare(**TASK)
        self.assertFalse(self.sent)

    def test_incomplete_and_unknown_are_not_proposals(self):
        plan = self.editor.prepare(**TASK)
        self.finish = "length"
        incomplete = self.editor.generate(self.approve(plan))
        self.assertEqual(incomplete.reason, "INCOMPLETE_OUTPUT")
        self.answer = None
        lost = self.approve(plan, "unknown")
        result = self.editor.generate(lost)
        self.assertEqual((result.status, result.receipt["status"]), ("HOLD", "UNKNOWN"))
        self.assertIsNone(result.diff)
        self.assertEqual(self.sdk.reconcile(lost.attempt_id), result.receipt)
        with self.assertRaisesRegex(InferenceError, "ATTEMPT_EXISTS"):
            self.approve(plan, key="unknown")
        self.assertEqual(len(self.sent), 2)
