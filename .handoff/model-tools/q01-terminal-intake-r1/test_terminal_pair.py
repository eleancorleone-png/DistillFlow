"""Synthetic Q01 D1 pair tests. Standard library only."""
import json
import sys
import unittest
from hashlib import sha256
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from terminal_intake import Expected
from terminal_pair import Stamp, TerminalView, compare_terminal_pair


class Pair(unittest.TestCase):
    def setUp(self):
        self.pin = Stamp(*(bytes([v])*32 for v in range(1, 7)), 7, 8, 100, 200)
        self.controller = object()
        raw = (b"Q01END02" + b"N"*16 + (1).to_bytes(8, "little")
               + (4).to_bytes(8, "little") + b"X"*32 + (3).to_bytes(8, "little")
               + (4).to_bytes(4, "little") + b"Y"*32)
        ack = b"synthetic-only-sender"
        self.expected = Expected(raw[8:24], sha256(raw).digest(), sha256(ack).digest())
        self.v = TerminalView(self.pin, self.controller, raw, ack)

    def check(self, why, **changes):
        params = dict(pin=self.pin, controller=self.controller, expected=self.expected,
                      before=self.v, after=self.v._replace())
        params.update(changes)
        self.assertEqual(compare_terminal_pair(**params), dict(
            status="HOLD_NO_LINK", reason=why, authority=False, linked=False,
            dispatch=False, retry=False, cleanup_proven=False))

    def test_exact_is_still_hold(self):
        self.check("same_pair_bytes_only_not_provenance")

    def test_ten_stamp_members_at_both_edges(self):
        for field, val in self.pin._asdict().items():
            changed = val+1 if type(val) is int else b"Z"*32
            foreign = self.pin._replace(**{field: changed})
            for side in ("before", "after"):
                with self.subTest(field=field, side=side):
                    self.check(side + "_stamp", **{side:self.v._replace(held=foreign)})

    def test_controller_changes(self):
        for side in ("before", "after"):
            self.check(side+"_controller", **{side:self.v._replace(controller=object())})

    def test_ack_changes(self):
        self.check("after_sender_ack_bytes_mismatch", after=self.v._replace(sender_ack=b"control"))
        self.check("before_missing_or_oversized_raw_sender_ack", before=self.v._replace(sender_ack=b""))

    def test_terminal_changes(self):
        self.check("after_terminal_shape", after=self.v._replace(terminal=self.v.terminal[:-1]))
        self.check("before_terminal_bytes_mismatch",
                   before=self.v._replace(terminal=self.v.terminal[:-1]+b"A"))
        self.check("after_terminal_attempt_mismatch",
                   after=self.v._replace(terminal=self.v.terminal[:8]+b"B"+self.v.terminal[9:]))

    def test_incomplete_or_bad_context(self):
        self.check("missing_context", expected=None)
        self.check("missing_context", controller=None)
        self.check("missing_context", controller=123)
        self.check("missing_context", pin=self.pin._replace(observer=self.pin.custodian))
        for n in (False, True, 0, -1, 2**64):
            self.check("missing_context", pin=self.pin._replace(generation=n))
        self.check("after_stamp", after=None)


if __name__ == "__main__":
    result = unittest.main(exit=False).result
    if not result.wasSuccessful() or result.skipped:
        raise SystemExit(1)
    print(json.dumps(dict(passed=result.testsRun, synthetic=True,
                          status="HOLD_NO_LINK", accepted=False)))
