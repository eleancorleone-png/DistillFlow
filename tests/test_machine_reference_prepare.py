"""Focused machine entry checks; installed consumer is witnessed separately."""
from base64 import b64decode
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from distillflow import workspace_research as panel
from distillflow.state import digest


class MachineReferencePrepare(unittest.TestCase):
    def run_case(self, case, accept=True, add_untracked=False):
        with TemporaryDirectory() as scratch:
            home = Path(scratch)
            records = []
            def recheck(expected):
                return set(expected) == {p.name for p in home.iterdir()}
            def read(_):
                self.assertEqual(records[0]["read_observation"], "NO_READ_REQUESTED")
                self.assertEqual({p.name for p in home.iterdir()}, {
                    "research.sqlite3", "research.sqlite3-wal", "research.sqlite3-shm",
                })
                self.assertEqual(len(set(panel._machine_state_identity(home))), 3)
                if add_untracked:
                    (home / "untracked").touch()
                return records[0]["confirm"].encode() if accept else b"CANCEL"
            result = panel._machine_prepare(case, home, recheck=recheck, emit=records.append, read=read)
            return records, result

    def test_distinct_references_and_variant(self):
        references = []
        for case, line in (("no-backups", 67), ("no-save", 68), ("no-backups-variant", 67)):
            with self.subTest(case=case):
                records, result = self.run_case(case)
                self.assertIsNone(result)
                prompt, ready = records
                self.assertEqual(prompt["reference"]["line"], line)
                self.assertEqual(ready["status"], "PREPARED")
                self.assertEqual(ready["read_observation"], "RECORDED")
                raw = ready["candidate"].encode()
                self.assertEqual(ready["output_sha256"], digest(raw))
                packet = json.loads(raw)
                self.assertEqual(b64decode(packet["current_original_b64"]), panel._MACHINE_CASES[case])
                self.assertEqual(packet["history_reference"]["role"], "reference_only")
                references.append(packet["history_reference"]["original_b64"])
        self.assertNotEqual(references[0], references[1])
        self.assertEqual(references[0], references[2])

    def test_denied_discovery_and_confirmation(self):
        for case in ("unmatched", "unknown-constraint"):
            rows, answer = self.run_case(case)
            self.assertFalse(rows)
            self.assertIn(answer["status"], ("HOLD", "NO_MATCH"))
            self.assertEqual(answer["read_observation"], "NO_READ_REQUESTED")
        rows, answer = self.run_case("no-save", accept=False)
        self.assertEqual(len(rows), 1)
        self.assertEqual(answer, panel._machine_hold("NOT_CONFIRMED"))

    def test_untracked_file_during_consent_denies_before_read(self):
        rows, result = self.run_case("no-save", add_untracked=True)
        self.assertEqual(len(rows), 1)
        self.assertEqual(result, panel._machine_hold("REFERENCE_UNAVAILABLE"))
