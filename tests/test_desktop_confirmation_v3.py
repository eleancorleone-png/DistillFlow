"""Portable tests for desktop consent logic; no real Win32 dialog or editor."""
import json
from pathlib import Path, PureWindowsPath
import runpy
from types import SimpleNamespace
import unittest

ENTRY = Path(__file__).resolve().parents[1] / "tools" / "private_entry_v3.py"


class DesktopConsent(unittest.TestCase):
    def setUp(self):
        self.entry = runpy.run_path(str(ENTRY))
        self.request = SimpleNamespace(
            selection=PureWindowsPath("C:/scratch/stage"), action="register-and-prepare",
            project_directory=PureWindowsPath("C:/scratch/fixtures/example"),
            project_id="d0abc111-5613-4980-a448-25f410ac2299",
            current="REVISION", expected_binding="b" * 64)
        self.frame = dict(status="CONFIRM_LOCAL_RESULT_REGISTRATION", current="REVISION",
                          confirmation_id="a" * 32, binding_sha256="b" * 64)
        self.dialogs = []

    def decide(self, result, times=(1, 2)):
        clock = iter(times)
        def show(body):
            self.dialogs.append(body)
            return result
        return self.entry["_desktop_decider"](self.request, show, lambda: next(clock))

    def wire(self, **changes):
        return (json.dumps({**self.frame, **changes}, sort_keys=True, separators=(",", ":"))
                + "\n").encode("ascii")

    def test_only_fresh_yes_and_exact_binding_confirm(self):
        decide = self.decide(6)
        self.assertEqual(decide(self.wire()), b"CONFIRM REGISTER " + b"a" * 32)
        self.assertEqual(decide(self.wire()), b"DECLINE REGISTER")
        self.assertEqual(len(self.dialogs), 1)
        self.assertIn("Retained revision", self.dialogs[0])
        self.assertIn("b" * 64, self.dialogs[0])
        self.assertNotIn("a" * 32, self.dialogs[0])

    def test_no_cancel_and_timeout(self):
        for choice, times in ((7, (1, 2)), (2, (1, 2)), (6, (1, 46)), (0, (1, 2))):
            with self.subTest(choice=choice, times=times):
                self.assertEqual(self.decide(choice, times)(self.wire()), b"DECLINE REGISTER")

    def test_mismatched_or_malformed_never_prompts_and_consumes_attempt(self):
        for wire in (self.wire(binding_sha256="e" * 64), self.wire(current="ORIGINAL"),
                     self.wire(extra="not a decision"), self.wire() + b"\n", b"x" * 513):
            with self.subTest(wire=wire):
                decide = self.decide(6)
                self.assertEqual(decide(wire), b"DECLINE REGISTER")
                self.assertEqual(decide(self.wire()), b"DECLINE REGISTER")
        self.assertEqual(self.dialogs, [])

    def test_no_legacy_fallback_or_ambiguous_project_display(self):
        err = self.entry["Refused"]
        self.request.expected_binding = None
        with self.assertRaises(err):
            self.decide(6)
        self.request.expected_binding = "b" * 64
        self.request.project_directory = PureWindowsPath("C:/scratch/" + chr(0x202E) + "fake")
        with self.assertRaises(err):
            self.decide(6)

    def test_controller_requires_exact_private_readback(self):
        readback = self.entry["_selection_binding"]
        project, nonce, binding = self.request.project_id, "a" * 32, "b" * 64
        frame = dict(status="LOCAL_SELECTION_V1", nonce=nonce,
                     project_id=project, current="REVISION", binding_sha256=binding)
        self.assertEqual(readback(frame, nonce, project, "REVISION"), binding)
        for changed in (dict(nonce="c" * 32), dict(current="ORIGINAL"),
                        dict(project_id="other"), dict(draft="not allowed"),
                        dict(binding_sha256="not a binding")):
            with self.subTest(fields=changed):
                with self.assertRaises(self.entry["Refused"]):
                    readback({**frame, **changed}, nonce, project, "REVISION")

    def test_non_windows_desktop_entry_refuses(self):
        if __import__("os").name == "nt":
            self.skipTest("non-Windows refusal only")
        self.assertEqual(self.entry["desktop_session"](self.request), 73)
