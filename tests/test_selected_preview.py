"""Controlled protocol faults, not native FILE or independent authorization proof."""
from contextlib import nullcontext
from dataclasses import replace
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from distillflow import selected_preview as product
from distillflow._ollama import digest, wire
from distillflow.edit_intent_preflight import edit_intent_sha256


SOURCE = b'def sample():\n    return "--- Task ---"\n'
PICK = product._Choice("different-name.py", digest(SOURCE), str(len(SOURCE)),
                       "sample-project", "sample", "  保留\r\n原任务  ", "new-home")
IDENTITY = (1, 2, len(SOURCE), 3)
MANIFEST = "a" * 64


def _approved():
    return dict(task=PICK.task, target="selected.py", symbol=PICK.symbol, required=[])


INTENT = edit_intent_sha256(_approved(), MANIFEST)


def _prepared():
    return dict(status="PREPARED", authorized_dispatch=False, spec=str(PICK.spec),
                manifest_sha256=MANIFEST, edit_intent_sha256=INTENT)


def _exercise():
    return product._execute(PICK, IDENTITY, Path("install"),
                            dict(site_state="NOT_STARTED", prepared=False, authorized_dispatch=False))


class SelectProtocol(unittest.TestCase):
    def setUp(self):
        self.rows = []
        self.put(product, "_emit", self.rows.append)
        self.put(product.ui, "_read_line", lambda seconds: self.rows[-1]["challenge"].encode())
        self.put(product, "_metadata", Mock(return_value=IDENTITY))
        self.claim = self.put(product.pane, "_private_home", Mock())
        self.stage = self.put(product.prepare, "_prepare", Mock(side_effect=self.prepare))
        self.preview = self.put(product.edit, "_run", Mock(side_effect=TimeoutError))
        self.put(product.edit, "_path", lambda name, suffix: Path(name))
        self.put(product.prepare, "_engine", lambda: SimpleNamespace(held=lambda path: nullcontext()))
        spec = dict(_approved(), files={"selected.py": dict(expected_sha256=PICK.sha256,
                                                            expected_bytes=len(SOURCE))})
        self.catalog = (spec, SimpleNamespace(principal_id="operator", project_id=PICK.project,
                                             database=str(PICK.spec.parent / "local.p30db")),
                        (SimpleNamespace(label="selected.py", previous=None),))
        self.put(product.edit, "_catalog_inputs", Mock(return_value=self.catalog))

    def put(self, module, name, value):
        ctx = patch.object(module, name, value)
        self.addCleanup(ctx.stop)
        return ctx.start()

    @staticmethod
    def prepare(args):
        print(json.dumps(_prepared()))
        return 0

    def test_one_answer_or_no_site_or_prepare(self):
        for answer in (None, b"", b"YES", b"PREAPPROVED", TimeoutError()):
            with self.subTest(answer=answer), patch.object(product.ui, "_read_line",
                                                          side_effect=[answer]):
                result = _exercise()
                self.assertEqual((result["status"], result["site_state"]),
                                 ("NOT_APPROVED", "NOT_STARTED"))
        old = self.rows[-1]["challenge"].encode()
        with patch.object(product.ui, "_read_line", return_value=old):
            self.assertEqual(_exercise()["status"], "NOT_APPROVED")
        with patch.object(product.ui, "_now", side_effect=[1., 2., 61.]):
            self.assertEqual(_exercise()["status"], "NOT_APPROVED")
        self.claim.assert_not_called()
        self.stage.assert_not_called()
        self.preview.assert_not_called()

    def test_change_after_confirmation_before_effect(self):
        product._metadata.return_value = (1, 3, len(SOURCE), 4)
        self.assertNotEqual(_exercise()["status"], "PREVIEW")
        self.claim.assert_not_called()
        self.stage.assert_not_called()

    def test_stage_loss_unknown_no_rewrite(self):
        def interrupted(args):
            print(json.dumps(_prepared()))
            raise BrokenPipeError()

        self.stage.side_effect = interrupted
        row = _exercise()
        self.assertEqual((row["status"], row["site_state"], row["prepared"]),
                         ("HOLD", "PRIVATE_WRITES_POSSIBLE", False))
        self.assertFalse(row["authorized_dispatch"])
        self.stage.assert_called_once()
        self.preview.assert_not_called()

    def test_rejected_after_effect_not_reported_clean(self):
        def rejected(args):
            print(json.dumps(dict(status="REJECTED", authorized_dispatch=False, reason="EDIT_SCOPE")))
            return 2

        self.stage.side_effect = rejected
        row = _exercise()
        self.assertEqual((row["status"], row["site_state"]),
                         ("REJECTED", "PRIVATE_WRITES_POSSIBLE"))
        self.stage.assert_called_once()
        self.preview.assert_not_called()

    def test_damaged_or_unbound_stage_never_opens_catalog(self):
        record = _prepared()
        raw = json.dumps(record)
        for bad, code in ((raw, 2), (raw + "\n" + raw, 0), ("", 0), ("{" + '"status":"X",' + raw[1:], 0),
                          (raw.replace(INTENT, "b" * 64), 0),
                          (json.dumps(dict(record, spec="elsewhere")), 0),
                          (json.dumps(dict(record, authorized_dispatch=0)), 0)):
            def broken(args):
                print(bad)
                return code

            self.stage.side_effect = broken
            self.assertEqual(_exercise()["status"], "HOLD")
        self.preview.assert_not_called()
        product.edit._catalog_inputs.assert_not_called()

    def test_spec_drift_denied_before_preview(self):
        for field, value in (("task", PICK.task.strip()), ("target", "different.py"),
                             ("symbol", "other"), ("required", ["extra.py"])):
            with patch.dict(self.catalog[0], {field: value}):
                row = _exercise()
                self.assertEqual((row["status"], row["prepared"]), ("HOLD", True))
        self.preview.assert_not_called()

    def test_lost_preview_confirmation_preserves_known_preparation(self):
        writes = []

        def lost(args):
            writes.append(args.out)
            raise BrokenPipeError()

        self.preview.side_effect = lost
        row = _exercise()
        self.assertEqual((row["status"], row["prepared"], row["authorized_dispatch"]),
                         ("HOLD", True, False))
        self.assertEqual(writes, [str(PICK.out)])
        self.stage.assert_called_once()
        options = self.stage.call_args.args[0]
        self.assertTrue(options.retain_edit_intent_pin and options.approve_local_snapshot)
        self.assertEqual(options.task, PICK.task)
        self.preview.assert_called_once()
        preview = self.preview.call_args.args[0]
        self.assertEqual((preview.action, preview.manifest_sha256, preview.expected_edit_intent_sha256),
                         ("preview", MANIFEST, INTENT))

    def test_exact_request_not_task_substring(self):
        compiled = product._edit_task(PICK.task, PICK.symbol, PICK.target)
        content = "--- selected.py (current, byte 0) ---\n" + SOURCE.decode() + "\n--- Task ---\n"
        for text in (content + compiled, content + "prefix" + compiled,
                     content + compiled + "\n", content.replace("return", "RETURN") + compiled):
            request = wire(dict(messages=[dict(role="user", content=text)]))
            row = dict(request_sha256=digest(request))
            doc = dict(row, status="PREVIEW", manifest_sha256=MANIFEST, target=PICK.target,
                       symbol=PICK.symbol, source_sha256=PICK.sha256, context="advised",
                       reason="synthetic", selection=[[PICK.target, 0, len(SOURCE)]],
                       settings_sha256=digest(wire({})), request_utf8=request.decode())
            if text == content + compiled:
                self.assertEqual(product._request(doc, PICK, MANIFEST, row), request.decode())
                with self.assertRaises(ValueError):
                    product._request(doc, replace(PICK, task=PICK.task.strip()), MANIFEST, row)
                doc["selection"][0][1] = False
            with self.assertRaises(ValueError):
                product._request(doc, PICK, MANIFEST, row)
