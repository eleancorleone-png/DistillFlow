import base64
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from distillflow import selected_task_intent as intent


class SelectedTaskIntentTest(TestCase):
    def prepare(self, raw, *, expected=None):
        with patch.object(intent, "_selected_path", return_value=Path("selected.txt")), \
                patch.object(intent, "_read_stable", return_value=raw):
            return intent.prepare("selected", expected or intent.digest(raw), Path("installed"))

    def test_w06_label_and_verbatim_contract(self):
        raw = "Goal: 检查差异\r\nRequirement: Keep 24ms\r\nInference: tentative\r\n".encode()
        packet = self.prepare(raw)
        parsed = json.loads(base64.b64decode(packet["instruction_request"]["original_b64"]))
        self.assertEqual(packet["representation"], "structured")
        self.assertEqual(packet["selected_sha256"], intent.digest(raw))
        self.assertEqual([row["role"] for row in parsed["records"]],
                         ["goal", "confirmed", "inferred"])
        begin = len(b"Goal: ")
        end = begin + len("检查差异".encode())
        self.assertEqual(parsed["records"][0]["ranges"], [[begin, end]])
        plain = "Review it.\r\nKeep the newline.\n".encode()
        verbatim = self.prepare(plain)
        row = json.loads(base64.b64decode(verbatim["instruction_request"]["original_b64"]))
        self.assertEqual(verbatim["representation"], "verbatim")
        self.assertEqual(row["records"],
                         [{"role": "verbatim", "text": plain.decode(), "ranges": [[0, len(plain)]]}])

    def test_clarification_mixed_and_input_limits(self):
        raw = b"Goal: review\nConflict: contradictory\n"
        result = self.prepare(raw)
        start = raw.index(b"contradictory")
        self.assertEqual(result["status"], "CLARIFY")
        self.assertNotIn("instruction_request", result)
        self.assertEqual(result["clarification_ranges"], ((start, len(raw) - 1),))
        for invalid in (b"Plain task\r\nAmbiguity: unclear\r\n", b"\xef\xbb\xbftask",
                        "\u3000".encode(), b"\xff", b"\x00text", "\u0080task".encode(),
                        b"a" * 8193, b"1 " * 4096):
            with self.subTest(prefix=invalid[:12]), self.assertRaises(ValueError):
                self.prepare(invalid)
        with self.assertRaises(ValueError):
            self.prepare(b"current", expected=intent.digest(b"old"))

    def test_managed_parent_is_refused_before_read(self):
        with TemporaryDirectory() as d:
            project = Path(d) / "arbitrary-project"
            project.mkdir()
            (project / ".git").mkdir()
            target = project / "note.txt"
            target.write_bytes(b"test")
            with patch.object(intent, "_stage", return_value=target), \
                    patch.object(intent, "_read_stable") as read:
                with self.assertRaises(ValueError):
                    intent.prepare(str(target), intent.digest(b"test"), Path(d) / "installed")
                read.assert_not_called()

    def test_oversized_machine_packet_is_never_partially_emitted(self):
        with patch.object(intent, "prepare", return_value={"status": "UNSENT", "x": "x" * 98304}), \
                patch("sys.stdout", new_callable=io.StringIO) as stdout:
            self.assertEqual(intent.main(["--file", "irrelevant", "--sha256", "irrelevant"],
                                         installed_root=Path("installed")), 2)
            self.assertEqual(json.loads(stdout.getvalue())["status"], "HOLD")
