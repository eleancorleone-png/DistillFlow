"""Fabricated WMI data-buffer sequences, not an ETL sample or a collection."""
import json
from pathlib import Path
from struct import pack_into
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_source_join import END, READ, SOURCE, TICK, fixture
from buffer_stream import Witness, join_buffer_streams
from q02_intake import MAX_BYTES, digest
from stream_r1 import commitment


def sample(data, reverse_disk=False):
    f = fixture(data)
    raw = f["sealed"]
    order = (72, 200)
    if reverse_disk:
        # Independently lay out two physical buffers. Their disk order is
        # deliberately opposite to the claimed Read -> OpEnd delivery order.
        first, last = bytearray(256), bytearray(256)
        first[:72] = last[:72] = raw[:72]
        pack_into("<I", first, 0, len(first))
        pack_into("<I", last, 0, len(last))
        pack_into("<I", first, 48, 176)
        pack_into("<I", last, 48, 200)
        first[72:172], last[72:200] = raw[200:300], raw[72:200]
        raw, order = bytes(first + last), (328, 72)
        refs = json.loads(f["pin"])
        refs["payload"] = digest(raw)
        f["pin"] = f["manifest"] = json.dumps(refs, sort_keys=True, separators=(",", ":")).encode()
        f["plan"] = f["plan"]._replace(refs_sha256=digest(f["pin"]))
        ctx = dict(attempt=refs["attempt"], generation=refs["generation"],
                   original_sha256=refs["payload"], intent_sha256=digest(f["pin"]))
        f["seal_digest"] = f["read_digest"] = commitment(ctx, [
            ("buffer", 0, TICK-1, 72, 176, bytes(first)),
            ("buffer", 1, TICK-1, 72, 200, bytes(last))])
        f["seal_event_digest"] = f["read_event_digest"] = commitment(ctx, [
            ("event", 0, READ.qpc, 80, 128, bytes(last[72:200])),
            ("event", 1, END.qpc, 80, 100, bytes(first[72:172]))])
    return dict(plan=f["plan"], read=f["read"], pin=f["pin"], manifest=f["manifest"],
                sealed_chunks=(raw,), readback_chunks=(bytes(bytearray(raw)),),
                seal_witness=Witness(order, f["seal_digest"], f["seal_event_digest"]),
                read_witness=Witness(order, f["read_digest"], f["read_event_digest"]))


def verify_stream_projection(data):
    f = sample(data, reverse_disk=True)
    a, b = f["sealed_chunks"][0], f["readback_chunks"][0]
    f["sealed_chunks"] = (a[i:i+73] for i in range(0, len(a), 73))
    f["readback_chunks"] = (b[:71], b[71:259], b[259:407], b[407:])
    v = join_buffer_streams(**f)
    if (v["reason"] != "SYNTHETIC_READ_PAIR_ONLY" or v["buffer_count"] != 2
            or v["event_count"] != 2 or v["gate"] != "HOLD_NOT_ARMABLE" or v["accepted"]):
        raise ValueError("stream_projection")
    return dict(v, event_source="synthetic_wire_buffers", binding_source="synthetic_sidecar")


class Stream(unittest.TestCase):
    def setUp(self):
        self.f = sample(SOURCE[3072:])
        self.raw = self.f["sealed_chunks"][0]

    def check(self, reason, side=None, **changes):
        v = join_buffer_streams(**(self.f | changes))
        self.assertEqual(v["reason"], reason)
        if side:
            self.assertEqual(v["side"], side)
        self.assertEqual((v["gate"], v["stopEffect"]), ("HOLD_NOT_ARMABLE", "UNVERIFIED"))
        self.assertIsNone(v["qualified_bytes"])
        for key in ("accepted", "arm", "retry", "authenticated", "source_proven",
                    "kernel_capture", "actual_etl_read", "qualified"):
            self.assertIs(v[key], False)
        if reason != "SYNTHETIC_READ_PAIR_ONLY":
            self.assertNotIn("observed_bytes", v)
        return v

    def test_all_split_points_and_bytewise(self):
        for i in range(1, len(self.raw)):
            v = self.check("SYNTHETIC_READ_PAIR_ONLY", sealed_chunks=(self.raw[:i],self.raw[i:]))
            self.assertEqual(v["buffer_count"], 1)
        v = self.check("SYNTHETIC_READ_PAIR_ONLY", readback_chunks=(bytes([x]) for x in self.raw))
        self.assertEqual(v["returned_interval"], [3072,4096])

    def test_delivery_not_derived_from_disk_order(self):
        v = verify_stream_projection(SOURCE[3072:])
        self.assertEqual((v["buffer_count"],v["event_count"],v["stream_bytes"]), (2,2,512))
        for order in ((72,72), (72,True), (72,201), (72,), (72,200,300)):
            self.check("DELIVERY", "READBACK", read_witness=self.f["read_witness"]._replace(delivery=order))
        self.check("EVENT_STREAM", "SEAL", seal_witness=self.f["seal_witness"]._replace(delivery=(200,72)))

    def test_truncated_or_trailing(self):
        for size in (0,1,71,72,199,304,511):
            self.check("TRUNCATED_HEADER" if size<72 else "TRUNCATED_BUFFER", "SEAL",
                       sealed_chunks=(self.raw[:size],) if size else ())
        self.check("TRUNCATED_HEADER", "READBACK", readback_chunks=(self.raw,b"X"))

    def test_no_unknown_or_compressed_buffers(self):
        for off, value, why in [(52,64,"COMPRESSED"), (52,1,"UNSUPPORTED_BUFFER"),
                                (54,4,"UNSUPPORTED_BUFFER"), (54,65535,"UNSUPPORTED_BUFFER"),
                                (48,520,"BUFFER_EXTENT"), (48,303,"BUFFER_EXTENT"),
                                (0,71,"BUFFER_EXTENT"), (0,MAX_BYTES+8,"BUFFER_EXTENT")]:
            raw = bytearray(self.raw)
            pack_into("<I" if off < 52 else "<H",raw,off,value)
            self.check(why, "READBACK", readback_chunks=(bytes(raw),))

    def test_no_resync_or_wrong_payload_width(self):
        for off, value, why in [(74,0xC012,"EVENT_HEADER"), (76,65,"EVENT_HEADER"),
                                (112,99,"UNSUPPORTED_EVENT"), (72,127,"PAYLOAD_WIDTH"),
                                (200,105,"EVENT_HEADER")]:
            raw = bytearray(self.raw)
            pack_into("<H",raw,off,value)
            self.check(why, "SEAL", sealed_chunks=(bytes(raw),))
        self.check("EVENT_COVERAGE", "SEAL", sealed_chunks=(self.raw,self.raw))

    def test_limits_precede_unbounded_input(self):
        empty = bytearray(self.raw[:72])
        for pos in (0,48):
            pack_into("<I",empty,pos,72)
        self.check("BUFFER_LIMIT", "SEAL", sealed_chunks=(bytes(empty)*257,))
        self.check("BYTE_LIMIT", "READBACK", readback_chunks=(self.raw,bytes(MAX_BYTES)))

    def test_invalid_chunk_and_late_port_failure(self):
        def broken():
            yield self.raw
            raise OSError("private diagnostic not for output")
        for x in [b"", bytearray(self.raw), None]:
            self.check("CHUNK", "SEAL", sealed_chunks=(x,))
        self.check("INPUT_FAILURE", "READBACK", readback_chunks=broken())

    def test_no_substitution_for_original_or_side_commitment(self):
        self.check("BYTE_MISMATCH", readback_chunks=(self.raw[:-1]+b"X",))
        self.check("STREAM", "READBACK", read_witness=self.f["read_witness"]._replace(buffer_sha256="0"*64))
        self.check("SOURCE_PIN", plan=self.f["plan"]._replace(refs_sha256="0"*64))
        self.check("READ_PAIR", read=self.f["read"]._replace(requested=8191))


if __name__ == "__main__":
    result = unittest.main(exit=False).result
    if not result.wasSuccessful() or result.skipped:
        raise SystemExit(1)
    print(json.dumps(dict(passed=result.testsRun, synthetic=True, status="HOLD_NOT_ARMABLE", accepted=False)))
