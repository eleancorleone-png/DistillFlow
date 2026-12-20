"""Portable checks for the local picker seam, not a native Windows witness."""
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from distillflow import local_verify_result as product
from test_local_result_registration import Registration

HERE = Path(__file__).resolve().parents[1]
IDS = "d0abc111-5613-4980-a448-25f410ac2299"
NONCE = "a" * 32


class ProductFolderRead(unittest.TestCase):
    def setUp(self):
        # Reuse the existing registration model of the two directory guards and
        # exact retained envelope. No native Windows files are opened here.
        self.fixture = Registration()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.receipts = []
        self.manifest = dict(schema=product._PROJECT_SCHEMA, project_id=IDS, root_binding="workspace")

    def run_folder(self, load, guard=None):
        with patch.object(product, "_line", self.receipts.append), patch.object(product, "_document", load):
            return product._open(self.fixture.argv[:2], self.fixture.install, guard or self.fixture.guard,
                                 selection_nonce=NONCE, from_folder=True)

    def test_manifest_is_never_read_until_guard_accepts(self):
        read = Mock(return_value=self.manifest)
        with self.assertRaises(ValueError):
            self.run_folder(read, Mock(side_effect=ValueError))
        read.assert_not_called()
        self.assertEqual(self.receipts, [])

    def test_selected_folder_returns_metadata_only(self):
        for version, binding in (("ORIGINAL", "2" * 64), ("REVISION", "3" * 64)):
            with self.subTest(version=version):
                self.fixture.snapshot["current"] = version
                self.fixture.record["result"]["binding_sha256"] = binding
                read = Mock(return_value=self.manifest)
                self.assertEqual(self.run_folder(read), 0)
                read.assert_called_once_with(self.fixture.root / product._PROJECT, product._MAX_PROJECT)
                self.assertEqual(json.loads(self.receipts[-1]), dict(status="LOCAL_FOLDER_SELECTION_V1",
                                 nonce=NONCE, project_id=IDS, current=version, binding_sha256=binding))
        self.assertEqual(self.fixture.written, [])

    def test_different_root_seal_and_non_unsent_refuse_without_output(self):
        with self.assertRaises(ValueError):
            self.run_folder(lambda *_: {**self.manifest, "root_binding": "foreign"})
        self.fixture.active["status"] = "SENT"
        with self.assertRaises(ValueError):
            self.run_folder(lambda *_: self.manifest)
        self.assertEqual(self.receipts, [])
        self.assertEqual(self.fixture.written, [])


class ControllerRead(unittest.TestCase):
    def setUp(self):
        self.e = runpy.run_path(str(HERE / "tools/private_entry_v3.py"))
        self.globals = self.e["pick_local_result_metadata"].__globals__

    def test_folder_wire_has_no_supplied_project_id_version_or_digest(self):
        frame = ["select-folder-v1", NONCE, r"C:\approved\fixture"]
        raw = lambda x: json.dumps(x, separators=(",", ":")).encode("ascii")
        self.assertEqual(product._decode_private(raw(frame), frame[0]), (NONCE, frame[-1:]))
        for extra in (IDS, "REVISION", "b" * 64):
            with self.assertRaises(ValueError):
                product._decode_private(raw(frame + [extra]), frame[0])

    def test_only_exact_nonce_and_metadata_whitelisted(self):
        parse = self.e["_folder_selection_metadata"]
        row = dict(status="LOCAL_FOLDER_SELECTION_V1", nonce=NONCE, project_id=IDS,
                   current="REVISION", binding_sha256="b" * 64)
        self.assertEqual(parse(row, NONCE), {k:row[k] for k in ("project_id", "current", "binding_sha256")})
        for change in (dict(nonce="c" * 32), dict(binding_sha256="bad"), dict(project_id="bad"),
                       dict(current="UNKNOWN"), dict(draft="private"), dict(path="private")):
            with self.subTest(change=change):
                with self.assertRaises(ValueError):
                    parse(dict(row, **change), NONCE)

    def test_native_picker_inputs_refuse_unc_and_control_paths(self):
        validate = self.e["_selected_folder_text"]
        self.assertEqual(validate(r"C:\approved\fixture"), r"C:\approved\fixture")
        for path in (r"\\remote\workspace", r"C:/forward/slashes",
                     r"C:\approved\name" + chr(0x202e), r"C:\approved\*"):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    validate(path)

    def test_cancel_is_one_shot_and_no_child_read(self):
        picked = Mock(return_value=None)
        read = Mock()
        install = Mock(return_value=(None, None, Path("root"), Path("launcher"), None))
        args = dict(installer=Path("i"), product_archive=Path("p"), product_workspace=Path("w"))
        fake_sys = SimpleNamespace(flags=SimpleNamespace(isolated=1, no_site=1),
                                   dont_write_bytecode=True)
        with patch.dict(self.globals, dict(os=SimpleNamespace(name="nt"), sys=fake_sys,
                    _choose_local_folder=picked, _pinned_installation=install,
                    _read_selected_folder=read)):
            self.assertEqual(self.e["pick_local_result_metadata"](**args), (73, None))
            self.assertEqual(self.e["pick_local_result_metadata"](**args), (73, None))
        picked.assert_called_once_with()
        read.assert_not_called()


class StartupComposition(unittest.TestCase):
    def run_native_stub(self, path, status):
        e = runpy.run_path(str(HERE / "tools/private_entry_v3.py"))
        run = e["pick_and_confirm_desktop"]
        choose = Mock(return_value=path)
        read = Mock(return_value=dict(project_id=IDS, current="REVISION", binding_sha256="b" * 64))
        confirm = Mock(return_value=status)
        install = Mock(return_value=(None, None, Path("root"), Path("launcher"), None))
        fake_sys = SimpleNamespace(flags=SimpleNamespace(isolated=1, no_site=1),
                                   dont_write_bytecode=True)
        args = dict(installer=Path("i"), product_archive=Path("p"), product_workspace=Path("w"),
                    assets=Path("a"), assets_sha256="c" * 64, selection=Path("stage"))
        with patch.dict(run.__globals__, dict(os=SimpleNamespace(name="nt"), sys=fake_sys,
                        _choose_local_folder=choose, _pinned_installation=install,
                        _read_selected_folder=read, desktop_session=confirm)):
            result = run(**args)
            self.assertEqual(run(**args), 73)
            with self.assertRaises(TypeError):
                run(**args, project_id="not accepted from caller")
        return result, read, confirm

    def test_the_folder_choice_does_not_approve_registration(self):
        status, read, confirm = self.run_native_stub(None, 0)
        self.assertEqual(status, 73)
        read.assert_not_called()
        confirm.assert_not_called()

    def test_second_explicit_confirmation_uses_guarded_metadata_and_propagates_unknown(self):
        path = r"C:\approved\fixture"
        status, read, confirm = self.run_native_stub(path, 74)
        self.assertEqual(status, 74)
        read.assert_called_once_with(Path("root"), Path("launcher"), path)
        request, = confirm.call_args.args
        self.assertEqual(str(request.project_directory), path)
        self.assertEqual((request.project_id, request.current, request.expected_binding),
                         (IDS, "REVISION", "b" * 64))
        self.assertIsNone(request.selection_sha256)
