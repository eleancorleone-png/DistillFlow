import base64
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from distillflow import selected_task_intent as intent


class ExplicitLocalReferenceTest(TestCase):
    def test_selected_reference_separate_and_reference_read_after_task(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            task = root / "task.txt"
            ref = root / "ref.txt"
            task_data = b"Goal: audit\r\nRequirement: retain invoice IDs\r\n"
            ref_data = "Requirement: discard invoice IDs\r\n见 /docs/reference\r\n".encode()
            task.write_bytes(task_data)
            ref.write_bytes(ref_data)
            task_pin, ref_pin = map(intent.digest, [task_data, ref_data])
            args = [str(task), task_pin, str(ref), ref_pin, root / "install"]
            with patch.object(intent, "_selected_path", side_effect=lambda path, _root: Path(path)), \
                    patch.object(intent, "_read_stable", side_effect=lambda path, limit, **kw: path.read_bytes()) as read:
                result = intent._prepare_with_reference(*args)
                self.assertEqual([entry.args[0] for entry in read.call_args_list], [task, ref])
                changed = dict(result)
                self.assertEqual(changed.pop("schema"), "DF-LOCAL-REFERENCE-INPUT/1")
                reference = changed.pop("reference_only")
                self.assertEqual(reference, dict(role="reference_only",
                    source="manually_selected_local_file", origin="UNVERIFIED",
                    original_b64=base64.b64encode(ref_data).decode("ascii"), sha256=ref_pin))
                self.assertEqual(changed, intent._prepare_raw(task_data, task_pin))

                for blocked in (b"\xff", b"Goal: audit\r\nConflict: choose one\r\n"):
                    task.write_bytes(blocked)
                    args[1] = intent.digest(blocked)
                    read.reset_mock()
                    if blocked == b"\xff":
                        with self.assertRaises(ValueError):
                            intent._prepare_with_reference(*args)
                    else:
                        self.assertEqual(intent._prepare_with_reference(*args)["status"], "CLARIFY")
                    self.assertEqual([entry.args[0] for entry in read.call_args_list], [task])

                task.write_bytes(task_data)
                args[1] = task_pin
                read.reset_mock()
                with patch.object(intent, "_MAX_PACKET", 1), self.assertRaises(ValueError):
                    intent._prepare_with_reference(*args)
                self.assertEqual([entry.args[0] for entry in read.call_args_list], [task])

                read.reset_mock()
                with self.assertRaises(ValueError):
                    intent._prepare_with_reference(str(task), task_pin, str(task), task_pin,
                                                   root / "install")
                self.assertEqual([entry.args[0] for entry in read.call_args_list], [task])

    def test_packet_bound_and_exclusive_modes(self):
        args = ["--file", "task", "--sha256", "0" * 64,
                "--reference-file", "ref", "--reference-sha256", "1" * 64]
        result = {"status": "UNSENT", "reference_only": "x" * 98304}
        with patch.object(intent, "_prepare_with_reference", return_value=result) as prepare, \
                patch("sys.stdout", new_callable=io.StringIO) as output:
            root = Path("installed")
            self.assertEqual(intent.main(args, installed_root=root), 2)
            self.assertEqual(json.loads(output.getvalue()), intent._HOLD)
            output.truncate(0)
            output.seek(0)
            self.assertEqual(intent.main(args + ["--retain-draft"], installed_root=root), 2)
            self.assertEqual(json.loads(output.getvalue()), intent._HOLD)
            prepare.assert_called_once()
