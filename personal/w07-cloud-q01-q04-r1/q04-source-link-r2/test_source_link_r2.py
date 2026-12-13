"""Run with python -I -B test_source_link_r2.py; synthetic, not live evidence."""
import runpy
import unittest
from pathlib import Path

api = runpy.run_path(str(Path(__file__).with_name("verify_source_link_r2.py")))
check = api["check_links"]
verify = api["verify"]
# q04_e_stdout33_r1.c public wire format, artificial nonce, never a role receipt.
FRAME = b"E0123456789abcdef0123456789abcdef"
PINS = {"frame": "c69947303dd365ee988ce439d490bdc8f21680bec247508843f5404113e18569"}
TREE = "602bc1294e3a1dc9f50cf9ab252ce369c0c1544a"


class Synthetic(unittest.TestCase):
    def test_frame(self):
        self.assertEqual(check({"frame": FRAME}, PINS, TREE), "LINK_ONLY")

    def test_wrong_path(self):
        self.assertEqual(check({"other": FRAME}, PINS, TREE), "HOLD_MEMBER_MISSING")

    def test_wrong_digest(self):
        self.assertEqual(check({"frame": FRAME[::-1]}, PINS, TREE), "HOLD_MEMBER_MISMATCH")

    def test_extra_file(self):
        self.assertEqual(check({"frame": FRAME, "more": b""}, PINS, TREE), "HOLD_TREE_MISMATCH")

    def test_unknown(self):
        self.assertEqual(check({"frame": FRAME}, {}, TREE), "HOLD_UNKNOWN")
        self.assertEqual(verify(None, None)["status"], "HOLD_UNKNOWN")

    def test_frame_is_not_archive(self):
        r = verify(FRAME, b"{}")
        self.assertEqual(r["status"], "HOLD_ARCHIVE_PIN")
        self.assertFalse(r["live_origin_verified"] or r["authorization"] or r["retry"])

    def test_even_success_is_not_activation(self):
        r = api["receipt"]("OFFLINE_SOURCE_LINK_ONLY")
        self.assertEqual(r["candidate_execution"], "not_run")
        self.assertFalse(any(r[k] for k in ("live_origin_verified", "authorization",
                                         "personal_acceptance", "formal_acceptance")))


if __name__ == "__main__":
    unittest.main()
