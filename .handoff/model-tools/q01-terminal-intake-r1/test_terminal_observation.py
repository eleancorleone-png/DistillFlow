"""Q1WTEST1 + D2 portable projection regression, no I/O."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_terminal_window as old
from terminal_observation import PacketPin, Observation, compare_observations


class Packets(unittest.TestCase):
    def setUp(self):
        w = old.Window()
        w.setUp()
        v = w.args["first"]
        pin = PacketPin(b"A"*16, b"K"*32, b"V"*8+b"F"*16, w.args["expected"])
        self.header = struct.pack(">8s16sQ32sI", b"Q1WTEST1", pin.attempt,
                                  v.held.generation, pin.keyset, len(v.sender_ack))
        self.obs = Observation(pin.file_id, self.header+v.terminal+v.sender_ack, v.controller)
        self.args = dict(held=w.open, controller=v.controller, pin=pin, floor=w.floor,
                         before=w.before, after=w.after, first=self.obs, last=self.obs)

    def check(self, reason, **changes):
        self.assertEqual(compare_observations(**(self.args | changes)), dict(
            reason=reason, status="HOLD_NO_LINK", authority=False, linked=False,
            dispatch=False, retry=False, cleanup_proven=False))

    def test_exact_and_cross_attempt_repackaging(self):
        self.check("window_and_pair_consistent_only")
        data = self.obs.packet
        for i in (0, 8, 24, 32, 64):
            changed = data[:i] + bytes([data[i]^1]) + data[i+1:]
            for edge, key in (("before", "first"), ("after", "last")):
                self.check(edge+"_packet_binding", **{key:self.obs._replace(packet=changed)})

    def test_object_and_db_distinct_pins(self):
        self.check("after_terminal_object", last=self.obs._replace(file_id=b"T"*24))
        self.check("before_terminal_object", first=self.obs._replace(file_id=bytearray(self.obs.file_id)))
        h = self.args["held"]
        different = h._replace(frozen=h.frozen._replace(db_file=sha256(self.obs.file_id).digest()))
        self.check("after_open_changed", after=self.args["after"]._replace(held=different))

    def test_exact_ack_boundary_and_terminal_not_just_header(self):
        p = self.obs.packet
        for raw in (p[:-1], p+b"\x00"):
            self.check("before_packet_binding", first=self.obs._replace(packet=raw))
        self.check("after_sender_ack_bytes_mismatch", last=self.obs._replace(packet=p[:-1]+b"!"))
        self.check("before_terminal_attempt_mismatch", first=self.obs._replace(packet=p[:76]+b"!"+p[77:]))
        self.check("after_controller", last=self.obs._replace(controller=object()))


if __name__ == "__main__":
    result = unittest.main(exit=False).result
    if not result.wasSuccessful() or result.skipped:
        raise SystemExit(1)
    print(json.dumps(dict(passed=result.testsRun, synthetic=True, status="HOLD_NO_LINK", accepted=False)))
