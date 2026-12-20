"""Portable unit evidence only: installed Windows custody needs native CI."""

from contextlib import contextmanager
import json
import os
from itertools import count
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from pathlib import Path
import unittest
from unittest.mock import patch

from distillflow import local_verify_result as module
from distillflow import personal_draft_workspace as workspace


class Registration(unittest.TestCase):
    def setUp(self):
        self.home = Path.cwd().anchor
        self.scratch = Path(self.home) / "sandbox"
        self.root = self.scratch / "set" / "project"
        self.stage = self.scratch / "adapter"
        self.install = self.scratch / module._SELECTION_LABEL
        self.id = "d0abc111-5613-4980-a448-25f410ac2299"
        self.argv = ["--directory", str(self.root), "--project-id", self.id,
                     "--registration-directory", str(self.stage), "--current", "ORIGINAL"]
        self.snapshot = {"current": "ORIGINAL"}
        self.record = {"result": {"binding_sha256": "2" * 64}}
        self.active = {"status": "UNSENT"}
        self.notes = []
        self.written = []
        self.answer = self.confirm
        self.times = [10] * 20
        self.stage_bindings = ["same"] * 10
        self.original_root = self.root
        self.live_entries = module._BASE | {module._LEAF}
        self.dest_handle_depth = 0
        tokens = count(0x44)

        @contextmanager
        def guard(path, installed_root, *, personal_draft, expected_entry_sets=None,
                  expected_entries=frozenset()):
            self.assertEqual(installed_root, self.install)
            self.assertTrue(personal_draft)
            if Path(path) == self.original_root:
                if expected_entry_sets is None:
                    self.assertEqual(self.live_entries, expected_entries)
                    yield "workspace"
                else:
                    self.assertIn(self.live_entries, expected_entry_sets)
                    yield "workspace", self.live_entries
            else:
                self.assertEqual(Path(path), self.stage)
                self.dest_handle_depth += 1
                try:
                    yield self.stage_bindings.pop(0)
                finally:
                    self.dest_handle_depth -= 1

        self.guard = guard

        def publish(stage, leaf, descriptor, limit, empty, check, *, bind_staged_object):
            self.assertEqual(stage, self.stage)
            self.assertEqual(leaf, "selection.json")
            self.assertEqual(empty, set())
            self.assertEqual(limit, 16384)
            self.assertTrue(bind_staged_object)
            self.assertEqual(self.dest_handle_depth, 1)
            check(empty)
            self.written.append(descriptor)

        replacements = dict(
            _read_file=lambda *_: (b"installed", object()), digest=lambda _: module._SELECTION_LAUNCH_PIN,
            os=type("SimulatedStat", (), {"path": type("P", (), {"samestat": staticmethod(lambda *_: True)})}),
            _registration_build=lambda _: (b"checked-provenance", object(), "3" * 40),
            _read_current=lambda *_: (self.snapshot, None, self.active),
            _open_record=lambda *_: self.record, _current_snapshot=lambda *_: self.snapshot,
            _confirmed_intent=lambda _: [dict(role="goal", text="private-no-output")],
            _publish=publish, _emit=self.notes.append,
            _read_line=lambda _: self.answer() if callable(self.answer) else self.answer,
            monotonic=lambda: self.times.pop(0), token_hex=lambda _: f"{next(tokens):032x}",
        )
        context = patch.multiple(module, **replacements)
        context.start()
        self.addCleanup(context.stop)

    def confirm(self):
        self.assertEqual(self.dest_handle_depth, 1)
        return f"CONFIRM REGISTER {self.notes[-1]['confirmation_id']}".encode()

    def run_writer(self):
        return module._register(self.argv, self.install, self.guard)

    def test_original_and_revision_use_exact_format_without_console_locator(self):
        self.assertEqual(self.run_writer(), 0)
        self.assertEqual(self.notes, [
            {"status": "CONFIRM_LOCAL_RESULT_REGISTRATION", "current": "ORIGINAL",
             "confirmation_id": f"{0x45:032x}"},
            {"status": "LOCAL_RESULT_REGISTERED", "current": "ORIGINAL"},
        ])
        self.assertEqual(json.loads(self.written[0]), {
            "schema": "DF-LOCAL-PREVIEW-SELECTION/1", "product_commit": "3" * 40,
            "launcher": str(self.install / "preview" / "launch.py"), "workspace": str(self.root),
            "project": self.id, "selector": f"{0x44:032x}", "binding": "2" * 64,
        })
        self.argv[-1] = self.snapshot["current"] = "REVISION"
        self.record = {"result": {"binding_sha256": "8" * 64}}
        self.assertEqual(self.run_writer(), 0)
        self.assertEqual(json.loads(self.written[1])["binding"], "8" * 64)

    def test_decline_or_expiry_does_not_publish(self):
        self.answer = None
        with self.assertRaises(ValueError):
            self.run_writer()
        self.answer = self.confirm
        self.times = [10, 10, 70]
        with self.assertRaises(ValueError):
            self.run_writer()
        self.assertFalse(self.written)

    def test_wrong_stale_version_and_outside_path_refuse_before_prompt(self):
        self.snapshot["current"] = "REVISION"
        with self.assertRaises(ValueError):
            self.run_writer()
        self.snapshot["current"] = "ORIGINAL"
        self.argv[5] = str(self.root / "foreign")
        with self.assertRaises(ValueError):
            self.run_writer()
        self.assertFalse(self.notes)
        self.assertFalse(self.written)

    def test_private_v2_requires_exact_binding_before_prompt(self):
        with self.assertRaises(ValueError):
            module._register(self.argv, self.install, self.guard, nonce="a" * 32,
                             expected_binding="9" * 64)
        self.assertEqual(self.notes, [])
        self.assertEqual(self.written, [])

    def test_private_v2_binds_prompt_then_still_requires_consent(self):
        self.answer = None
        with self.assertRaises(ValueError):
            module._register(self.argv, self.install, self.guard, nonce="a" * 32,
                             expected_binding="2" * 64)
        self.assertEqual(self.notes[0]["binding_sha256"], "2" * 64)
        self.assertEqual(self.notes[0]["current"], "ORIGINAL")
        self.assertEqual(self.written, [])

    def test_private_v2_same_kind_change_during_consent_refuses(self):
        def changed():
            self.record = {"result": {"binding_sha256": "8" * 64}}
            return self.confirm()
        self.answer = changed
        with self.assertRaises(ValueError):
            module._register(self.argv, self.install, self.guard, nonce="a" * 32,
                             expected_binding="2" * 64)
        self.assertEqual(self.written, [])

    def test_private_v2_exact_match_produces_existing_receipt_contract(self):
        self.assertEqual(module._register(self.argv, self.install, self.guard,
                         nonce="a" * 32, expected_binding="2" * 64), 0)
        self.assertEqual(json.loads(self.written[0])["binding"], "2" * 64)
        self.assertEqual(self.notes[-1]["status"], "REGISTERED_V1")
        self.assertNotIn("binding_sha256", self.notes[-1])

    def test_private_readonly_selection_exposes_only_current_binding(self):
        wire = []
        with patch.object(module, "_line", wire.append):
            self.assertEqual(module._open(self.argv[:4], self.install, self.guard,
                                          selection_nonce="a" * 32), 0)
        self.assertEqual(json.loads(wire[0]), dict(status="LOCAL_SELECTION_V1",
                         nonce="a" * 32, project_id=self.id, current="ORIGINAL",
                         binding_sha256="2" * 64))
        self.assertEqual(self.written, [])

    def test_private_readonly_selection_refuses_stale_data_and_no_stdout(self):
        wire = []
        self.active["status"] = "SENT"
        with patch.object(module, "_line", wire.append):
            with self.assertRaises(ValueError):
                module._open(self.argv[:4], self.install, self.guard, selection_nonce="a" * 32)
        self.assertEqual(wire, [])
        self.assertEqual(self.written, [])

    def test_destination_rebind_refuses_before_publish(self):
        self.stage_bindings = ["before", "changed"]
        with self.assertRaises(ValueError):
            self.run_writer()
        self.assertFalse(self.written)


    def test_prefed_and_prior_prompt_replay_make_no_registration(self):
        self.answer = b"CONFIRM REGISTER ORIGINAL"
        with self.assertRaises(ValueError):
            self.run_writer()
        self.answer = f"CONFIRM REGISTER {self.notes[-1]['confirmation_id']}".encode()
        with self.assertRaises(ValueError):
            self.run_writer()
        self.assertFalse(self.written)

    def test_unexpected_live_revision_cannot_publish_old_lineage(self):
        def changed():
            self.live_entries = module._EXTENDED | {module._LEAF}
            return self.confirm()
        self.answer = changed
        with self.assertRaises(ValueError):
            self.run_writer()
        self.assertFalse(self.written)


class GuardedPublish(unittest.TestCase):
    def test_rejects_acl_vetted_different_staged_object_before_bytes(self):
        with TemporaryDirectory() as path:
            root = Path(path)
            unrelated = root / "independent"
            unrelated.touch()
            fake_windows = SimpleNamespace(**{k: getattr(os, k) for k in
                                               ("path","fstat","fsync","rename")}, name="nt")
            with patch.object(workspace, "os", fake_windows):
                with self.assertRaises(workspace._WriteUnknown):
                    workspace._publish(root, "selection.json", b"must-not-write", 100, set(),
                                       lambda layout: unrelated.lstat() if layout else None,
                                       bind_staged_object=True)
            self.assertFalse((root / "selection.json").exists())
            pending = list(root.glob(workspace._PENDING + "*"))
            self.assertEqual(len(pending), 1)
            self.assertEqual(pending[0].read_bytes(), b"")


class InstalledRegistrationProvenance(unittest.TestCase):
    def test_real_installed_provenance_read_and_rejection(self):
        # Intentionally do not mock provenance, regex, filesystem or file identity.
        with TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "SOURCE-PROVENANCE.json"
            provenance = {"schema": "DF-PERSONAL-CLOUD-SOURCE/2",
                          "product_base": "1" * 40, "product_base_tree": "2" * 40,
                          "candidate_commit": "3" * 40, "candidate_tree": "4" * 40,
                          "blobs": {"preview/launch.py": "5" * 40}}

            def write(document):
                raw = (json.dumps(document, indent=2, sort_keys=True) + "\n").encode("ascii")
                path.write_bytes(raw)
                return raw

            expected = write(provenance)
            observed, info, candidate = module._registration_build(root)
            self.assertEqual((observed, candidate), (expected, "3" * 40))
            self.assertTrue(os.path.samestat(info, path.lstat()))
            for wrong in ({"schema": "DF-PERSONAL-CLOUD-SOURCE/3"},
                          {"candidate_commit": "f" * 39}, {"candidate_commit": "A" * 40},
                          {"candidate_commit": "z" * 40}):
                with self.subTest(wrong=wrong):
                    write(provenance | wrong)
                    with self.assertRaises(ValueError):
                        module._registration_build(root)


class FrozenHost(unittest.TestCase):
    def test_exact_pin_rotation_changes_no_predicate(self):
        from tools import freeze_local_registration_host_140 as f
        source = (Path(__file__).parents[1] / "tools/local_mcpb_host_preview_128.py").read_bytes()
        params = dict(candidate="3" * 40, label=f.LABEL,
                      archive_sha256="5" * 64, launcher_sha256=f.BASE_LAUNCH)
        rotated = f.freeze(source, **params)
        self.assertNotIn(f.BASE_CANDIDATE.encode("ascii"), rotated)
        self.assertNotIn(f.BASE_LABEL.encode("ascii"), rotated)
        self.assertEqual(source, rotated.replace(b"3" * 40, f.BASE_CANDIDATE.encode("ascii"))
                         .replace(f.LABEL.encode("ascii"), f.BASE_LABEL.encode("ascii")))
        for wrong in (dict(candidate=f.BASE_CANDIDATE), dict(label=f.BASE_LABEL),
                      dict(launcher_sha256="7" * 64), dict(archive_sha256="bad")):
            with self.subTest(field=wrong.keys()), self.assertRaises(ValueError):
                f.freeze(source, **(params | wrong))
        with self.assertRaises(ValueError):
            f.freeze(source + b"\n", **params)


if __name__ == "__main__":
    unittest.main()
