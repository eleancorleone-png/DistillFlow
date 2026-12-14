"""Portable pipe-boundary checks for the fixed Q02 fixture. No native calls."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_windows_metadata import check_pipe, FIXTURE, sources


class Range(unittest.TestCase):
    def test_returned_bytes_not_request(self):
        self.assertEqual(len(sources()), 2)
        observed = check_pipe(FIXTURE[3072:])
        self.assertEqual(observed["returned_interval"], [3072, 4096])
        self.assertEqual(observed["observed_bytes"], 1024)
        self.assertEqual(observed["unreturned_requested_bytes"], 7168)

    def test_reject_false_ranges_and_extra_output(self):
        valid = FIXTURE[3072:]
        for raw in (valid[:-1], valid+b"\0", valid+b"\0"*7168,
                    FIXTURE[:1024], FIXTURE[3071:-1], bytearray(valid)):
            with self.assertRaises(ValueError):
                check_pipe(raw)


if __name__ == "__main__":
    result = unittest.main(exit=False).result
    if not result.wasSuccessful() or result.skipped:
        raise SystemExit(1)
    print(json.dumps(dict(passed=result.testsRun, synthetic=True, status="HOLD_SOURCE_SCOPE", accepted=False)))
