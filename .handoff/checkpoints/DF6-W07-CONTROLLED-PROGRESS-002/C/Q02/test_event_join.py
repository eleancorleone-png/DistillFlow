"""Offline Q02 dual buffer projection + ordered synthetic event comparison."""
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[3] / "model-tools" /
                 "w07-offline-parallel-20261212-r1" / "q02")]
import test_pair_join as old
from event_join import Event, compare_events
from stream_r1 import commitment


class Events(unittest.TestCase):
    def setUp(self):
        fixture = old.Pair()
        fixture.setUp()
        self.a = Event(0, 1, 1, 2**53+1, 1)
        self.b = Event(1, 1, 2, 2**53, 1)
        self.ctx = fixture.ctx
        self.events = [self.a, self.b]
        self.expected = self.project(self.events)
        self.params = dict(manifest=fixture.pin, pin=fixture.pin, sealed=fixture.raw,
                           readback=fixture.raw, seal_layout=fixture.layout,
                           read_layout=fixture.layout[:], seal_digest=fixture.expected,
                           read_digest=fixture.expected, seal_events=self.events,
                           read_events=self.events[:], seal_event_digest=self.expected,
                           read_event_digest=self.expected)

    def project(self, events):
        return commitment(self.ctx, [("event", i, e.qpc, e.header, e.size, b"x"*e.size)
                                     for i, e in enumerate(events)])

    def check(self, reason, **changes):
        result = compare_events(**(self.params | changes))
        self.assertEqual(result["reason"], reason)
        self.assertEqual(result["gate"], "HOLD_NOT_ARMABLE")
        self.assertEqual(result["stopEffect"], "UNVERIFIED")
        for k in ("accepted", "arm", "retry", "authenticated"):
            self.assertIs(result[k], False)
        return result

    def test_exact_nonmonotone_observation_order(self):
        out = self.check("SYNTHETIC_BUFFERS_AND_EVENTS_ONLY")
        self.assertEqual(out["event_stream"], self.expected)
        self.assertEqual(out["event_count"], 2)

    def test_raw_bytes_and_commitment_equal_not_same_event_location(self):
        shifted = [self.a._replace(offset=2), self.b]
        self.assertEqual(self.project(shifted), self.expected)
        self.check("EVENT_LOCATION_OR_ORDER", read_events=shifted)

    def test_reordered_even_if_separately_recommitted(self):
        reversed_events = self.events[::-1]
        self.check("EVENT_STREAM", seal_events=reversed_events)
        self.check("EVENT_LOCATION_OR_ORDER", read_events=reversed_events,
                   read_event_digest=self.project(reversed_events))

    def test_clocks_and_stream_kind(self):
        self.check("EVENT_STREAM", seal_events=[self.a._replace(qpc=2**53), self.b])
        self.check("EVENT_STREAM", read_event_digest=self.params["seal_digest"])
        self.check("EVENT_STREAM", read_event_digest=None)

    def test_no_event_in_header_tail_or_across_buffers(self):
        for bad in [self.a._replace(offset=0), self.a._replace(offset=3),
                    self.a._replace(size=4), self.a._replace(buffer=-1),
                    self.b._replace(buffer=2), self.b._replace(qpc=2**64),
                    self.a._replace(buffer=False), self.b._replace(header=3)]:
            with self.subTest(bad=bad):
                self.assertEqual(self.check("EVENT_EXTENT", read_events=[bad])["side"],
                                 "READBACK")

    def test_overlap_absence_and_count_cap(self):
        self.check("EVENT_EXTENT", read_events=[self.b, self.b])
        self.check("EVENT_EXTENT", seal_events=[])
        self.check("EVENT_EXTENT", seal_events=[self.a]*257)

    def test_original_pair_has_priority(self):
        self.check("BYTE_MISMATCH", readback=b"other", read_events=[])
        self.check("STREAM", read_digest=None)


if __name__ == "__main__":
    result = unittest.main(exit=False).result
    if not result.wasSuccessful() or result.skipped:
        raise SystemExit(1)
    print(json.dumps(dict(passed=result.testsRun, synthetic=True,
                          status="HOLD_NOT_ARMABLE", accepted=False)))
