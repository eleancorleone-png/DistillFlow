"""Offline operator entrypoint tests; do not produce runtime evidence."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_personal_rt_coverage import packet


class CoverageCliTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.bundle = self.root / "bundle"
        self.bundle.mkdir()
        self.pins = self.root / "pins.json"

    def stage(self, reason="stop"):
        files, pins = packet("a" * 32, "r33-" + "b" * 32, reason)
        for name, raw in files.items():
            (self.bundle / name).write_bytes(raw)
        self.pins.write_text(json.dumps(pins), encoding="utf-8")

    def check_cli(self, expected, pins=None):
        proc = subprocess.run([sys.executable, "-B", "-m",
                               "distillflow.personal_rt_coverage_cli",
                               "--bundle-dir", str(self.bundle), "--pins", str(pins or self.pins)],
                              cwd=Path(__file__).resolve().parent.parent,
                              capture_output=True, text=True, check=False, timeout=10)
        self.assertEqual(proc.returncode,
                         {"OBSERVED_TERMINAL_STOP": 0, "OBSERVED_TERMINAL_LIMITED": 3, "UNKNOWN": 1}[expected],
                         proc.stderr)
        self.assertEqual(proc.stderr, "")
        data = json.loads(proc.stdout)
        self.assertEqual(data["status"], expected)
        self.assertEqual(data["pin_provenance"], "NOT_VERIFIED")
        for name in ("native_loss", "physical_tokens", "actual_bill"):
            self.assertIsNone(data[name])
        for name in ("formal_accepted", "independent_qualified", "terminal_release_allowed"):
            self.assertIs(data[name], False)
        self.assertNotIn("Observation event", proc.stdout)
        self.assertNotIn("answer", data)
        self.assertNotIn(str(self.root), proc.stdout)
        return data

    def test_stop_and_limited(self):
        for reason, expected in [("stop", "OBSERVED_TERMINAL_STOP"),
                                 ("length", "OBSERVED_TERMINAL_LIMITED")]:
            with self.subTest(reason=reason):
                self.stage(reason)
                before = {p.name: p.read_bytes() for p in self.bundle.iterdir()}
                self.assertEqual(self.check_cli(expected)["provider_reported"]["total"], 5)
                self.assertEqual(before, {p.name: p.read_bytes() for p in self.bundle.iterdir()})

    def test_missing_mismatch_and_oversize(self):
        self.stage()
        raw = self.bundle / "provider.raw.json"
        raw.unlink()
        self.assertIsNone(self.check_cli("UNKNOWN")["coverage"])
        raw.write_bytes(b"{}")
        self.check_cli("UNKNOWN")
        raw.write_bytes(b"x" * 1_048_577)
        self.check_cli("UNKNOWN")

    def test_inside_and_duplicate_pins(self):
        self.stage()
        inside = self.bundle / "pins.json"
        inside.write_bytes(self.pins.read_bytes())
        self.check_cli("UNKNOWN", inside)
        valid = self.pins.read_text(encoding="utf-8")
        self.pins.write_text('{"approved.json":"duplicate",' + valid[1:], encoding="utf-8")
        self.check_cli("UNKNOWN")

    def test_invalid_arguments_do_not_echo_input(self):
        extra = "DO_NOT_ECHO_ARGUMENT"
        proc = subprocess.run([sys.executable, "-B", "-m",
                               "distillflow.personal_rt_coverage_cli",
                               "--bundle-dir", str(self.bundle),
                               "--pins", str(self.pins), extra],
                              cwd=Path(__file__).resolve().parent.parent,
                              capture_output=True, text=True, check=False, timeout=10)
        self.assertEqual(proc.returncode, 2)
        self.assertNotIn(extra, proc.stdout + proc.stderr)
        self.assertEqual(proc.stderr, "")
        data = json.loads(proc.stdout)
        self.assertEqual(data["status"], "UNKNOWN")
        self.assertIs(data["formal_accepted"], False)
        self.assertIs(data["terminal_release_allowed"], False)
