"""Offline Q01 terminal pair + D2 projection tests."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_terminal_pair as old
from terminal_window import Cut, HeldOpen, compare_windowed_pair


class Window(unittest.TestCase):
    def setUp(self):
        fixture = old.Pair()
        fixture.setUp()
        self.qpc = 2**53 + 3
        stamp = fixture.pin._replace(until_qpc=self.qpc + 2)
        self.open = HeldOpen(stamp, *(bytes([i])*32 for i in range(9, 16)), 16, 1000)
        self.floor = Cut(self.open, 80, self.qpc - 1, "consumed_here")
        self.before = Cut(self.open, 90, self.qpc, "consumed_here")
        self.after = Cut(self.open, 99, self.qpc + 1, "consumed_here")
        self.args = dict(held=self.open, controller=fixture.controller, expected=fixture.expected,
                         floor=self.floor, before=self.before, after=self.after,
                         first=fixture.v._replace(held=stamp), last=fixture.v._replace(held=stamp))

    def check(self, reason, **overrides):
        out = compare_windowed_pair(**(self.args | overrides))
        self.assertEqual(out, dict(reason=reason, status="HOLD_NO_LINK", authority=False,
                                   linked=False, dispatch=False, retry=False, cleanup_proven=False))

    def test_equal_clocks_allowed(self):
        self.check("window_and_pair_consistent_only", before=self.floor, after=self.floor)
        self.check("window_and_pair_consistent_only")

    def test_one_count_rollback_beyond_double_precision(self):
        self.check("after_clock", after=self.after._replace(qpc=self.qpc - 1))
        self.check("before_clock", before=self.before._replace(tick=79))

    def test_exact_expiry_or_wrong_width(self):
        self.check("after_clock", after=self.after._replace(tick=100))
        self.check("after_clock", after=self.after._replace(qpc=self.qpc + 2))
        self.check("invalid_open_pin", held=self.open._replace(
            frozen=self.open.frozen._replace(until_qpc=2**63)))
        self.check("floor_clock", floor=self.floor._replace(tick=True))

    def test_same_stamp_does_not_imply_same_open(self):
        for field in self.open._fields[1:]:
            with self.subTest(field=field):
                x = getattr(self.open, field)
                bad = self.open._replace(**{field:x+1 if type(x) is int else b"U"*32})
                self.check("after_open_changed", after=self.after._replace(held=bad))

    def test_ledger_and_aliases(self):
        self.check("floor_open_changed", floor=None)
        self.check("before_ledger", before=self.before._replace(status="reserved"))
        self.check("after_ledger", after=self.after._replace(status="revoked"))
        self.check("invalid_open_pin", held=self.open._replace(
            enrollment_record=self.open.warrant_record))

    def test_original_ack_remains_required(self):
        self.check("after_sender_ack_bytes_mismatch",
                   last=self.args["last"]._replace(sender_ack=b"other"))


if __name__ == "__main__":
    result = unittest.main(exit=False).result
    if not result.wasSuccessful() or result.skipped:
        raise SystemExit(1)
    print(json.dumps(dict(passed=result.testsRun, synthetic=True,
                          status="HOLD_NO_LINK", accepted=False)))
