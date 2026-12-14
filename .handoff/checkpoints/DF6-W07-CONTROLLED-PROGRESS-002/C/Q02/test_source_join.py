"""Synthetic wire buffers only; no ETL file, capture, live identity or STOP."""
import json
from pathlib import Path
from struct import pack, pack_into
import sys
import unittest
from uuid import UUID

HERE = Path(__file__).resolve().parent
NATIVE = HERE.parents[2] / "W07-Q02-Q04-NATIVE-LINK-AND-Q03-ORDER-20261214/q02"
sys.path[:0] = [str(HERE), str(HERE.parents[3] / "model-tools" /
                 "w07-offline-parallel-20261212-r1" / "q02"), str(NATIVE)]
from event_join import Event
import kernel_decoder_r1 as kernel
from q02_intake import FIELDS, digest
from source_join import Expectation, Observation, join_short_read
from stream_r1 import commitment

TICK = 2**53 + 1
READ = Event(0, 72, 128, TICK, 80)
END = Event(0, 200, 100, TICK+2, 80)
BIND = kernel.Binding(b"A"*16, 5, b"S"*16, b"V"*8+b"F"*16)
SOURCE = bytes((i*13+(i>>8))&255 for i in range(4096))


def fixture(data, version=1, edit=None, events=(READ, END), filled=304):
    """Write wire bytes by explicit offsets, independently of the parser."""
    raw = bytearray(512)
    pack_into("<I", raw, 0, 512)
    pack_into("<Q", raw, 16, TICK-1)
    pack_into("<H", raw, 42, 3)
    pack_into("<I", raw, 48, filled)
    for e, desc in [(READ, (15, version, 0, 4, 0, 15, 0x120)), (END, (24, 0, 0, 4, 0, 24, 0x60))]:
        pack_into("<HHHHIIQ", raw, e.offset, e.size, 0xC013, 64, 0, 777, 42, e.qpc)
        raw[e.offset+24:e.offset+40] = UUID("EDD08927-9CC4-4E65-B970-C2560FB5C289").bytes_le
        pack_into("<HBBBBHQ", raw, e.offset+40, *desc)
    thread = 777 if version else 2**33+777
    raw[152:200] = (pack("<QQQQIIII", 3072, 91, 92, 93, thread, 8192, 0, 0)
                    if version else pack("<QQQQQII", 3072, 91, thread, 92, 93, 8192, 0))
    # Deliberately NOT 1024. ExtraInformation is a raw pinned value, not a byte count.
    pack_into("<QQI", raw, 280, 91, 71, 0)
    if edit:
        edit(raw)
    sealed = bytes(raw)
    refs = {k: digest(k.encode()) for k in FIELDS}
    refs.update(schema="Q02.sealed_refs.v1", payload=digest(sealed))
    pin = json.dumps(refs, sort_keys=True, separators=(",", ":")).encode()
    ctx = dict(attempt=refs["attempt"], generation=refs["generation"],
               original_sha256=refs["payload"], intent_sha256=digest(pin))
    layout = [(0, 512, TICK-1, 72, filled)]

    def project(stream):
        return (commitment(ctx, [("buffer", 0, TICK-1, 72, filled, stream)]),
                commitment(ctx, [("event", i, e.qpc, e.header, e.size,
                                    stream[e.offset:e.offset+e.size]) for i,e in enumerate(events)]))

    back = bytes(bytearray(sealed))
    a, x = project(sealed)
    b, y = project(back)
    request = kernel.Pin(BIND, version, 42, 91, 92, 93, thread, 3072, 8192, 71)
    return dict(plan=Expectation(digest(pin), digest(SOURCE), request, 3, TICK, TICK+2),
                read=Observation(BIND, SOURCE, 3072, 8192, data),
                manifest=pin, pin=pin, sealed=sealed, readback=back,
                seal_layout=layout, read_layout=layout[:], seal_digest=a, read_digest=b,
                seal_events=list(events), read_events=list(events),
                seal_event_digest=x, read_event_digest=y)


def verify_pipe_projection(data):
    """Only 'data' is from the hosted ReadFile. All event/identity inputs are invented here."""
    result = join_short_read(**fixture(data))
    if (result["reason"] != "SYNTHETIC_READ_PAIR_ONLY" or result["observed_bytes"] != 1024
            or result["gate"] != "HOLD_NOT_ARMABLE" or result["accepted"]):
        raise ValueError("synthetic_projection")
    return dict(result, event_source="synthetic_wire_buffers", binding_source="synthetic_sidecar")


class Join(unittest.TestCase):
    def check(self, why, fields):
        result = join_short_read(**fields)
        self.assertEqual(result["reason"], why)
        self.assertEqual(result["gate"], "HOLD_NOT_ARMABLE")
        self.assertEqual(result["stopEffect"], "UNVERIFIED")
        self.assertIsNone(result["qualified_bytes"])
        for key in ("accepted", "authenticated", "retry", "arm", "qualified",
                    "kernel_capture", "actual_etl_read", "source_proven"):
            self.assertIs(result[key], False)
        if why != "SYNTHETIC_READ_PAIR_ONLY":
            self.assertNotIn("observed_bytes", result)
        return result

    def test_wire_widths_and_returned_not_requested_or_extra(self):
        from run_windows_metadata import check_pipe
        data = SOURCE[3072:]
        self.assertEqual(digest((HERE/"kernel_decoder_r1.py").read_bytes().replace(b"\r\n", b"\n")),
                         "984d7b8d8f3a8649306e40c561a11d67345c98c607aecc9291af7af01cb547eb")
        for version in (0, 1):
            result = self.check("SYNTHETIC_READ_PAIR_ONLY", fixture(data, version))
            self.assertEqual(result["event_count"], 2)
            self.assertEqual(check_pipe(data), {k:result[k] for k in check_pipe(data)})
            self.assertEqual(result["observed_bytes"], 1024)
        self.assertEqual(verify_pipe_projection(data)["returned_interval"], [3072, 4096])

    def test_dual_projection_first(self):
        fields = fixture(SOURCE[3072:])
        self.check("BYTE_MISMATCH", fields | dict(readback=b"other"))
        self.check("EVENT_STREAM", fields | dict(read_event_digest="0"*64))
        self.check("STREAM", fields | dict(read_digest=None))

    def test_mismatched_read_binding_and_request(self):
        f = fixture(SOURCE[3072:])
        for binding in [BIND._replace(attempt=b"X"*16), BIND._replace(generation=6),
                        BIND._replace(source_session=b"Q"*16), BIND._replace(volume_file_id=b"Y"*24)]:
            self.check("READ_PAIR", f | dict(read=f["read"]._replace(binding=binding)))
        self.check("SOURCE_PIN", f | dict(plan=f["plan"]._replace(refs_sha256="a"*64)))
        self.check("READ_PAIR", f | dict(read=f["read"]._replace(requested=8191)))
        self.check("READ_PAIR", f | dict(read=f["read"]._replace(offset=3073, returned_data=SOURCE[3073:])))

    def test_returned_bytes(self):
        for data in (SOURCE[3073:], SOURCE[:1024], SOURCE[3072:]+bytes(7168), bytearray(SOURCE[3072:])):
            self.check("RETURNED_RANGE", fixture(data))
        f = fixture(SOURCE[3072:])
        self.check("RETURNED_RANGE", f | dict(read=f["read"]._replace(source=b"X"+SOURCE[1:])))

    def test_wire_header_recommitted_not_trusted(self):
        for pos in (0, 16, 42, 48, 52, 54, 74, 76, 78, 96, 202, 204, 224):
            reason = "BUFFER_HEADER" if pos < 72 else "EVENT_HEADER"
            self.check(reason, fixture(SOURCE[3072:], edit=lambda raw:raw.__setitem__(pos,raw[pos]^1)))
        self.check("EVENT_HEADER", fixture(SOURCE[3072:], edit=lambda raw:pack_into("<H",raw,200,65535)))

    def test_pair_semantics_after_recommit(self):
        for pos in (84, 112, 114, 152, 160, 168, 176, 184, 188, 196, 240, 280, 288, 296):
            self.check("READ_PAIR", fixture(SOURCE[3072:], edit=lambda raw:raw.__setitem__(pos,raw[pos]^1)))
        self.check("READ_PAIR", fixture(SOURCE[3072:], events=(END,READ)))

    def test_clock_and_descriptor_must_match_bytes(self):
        self.check("EVENT_COVERAGE", fixture(SOURCE[3072:], events=(READ._replace(qpc=TICK-1), END)))
        self.check("EVENT_COVERAGE", fixture(SOURCE[3072:], events=(READ._replace(header=79), END)))
        f = fixture(SOURCE[3072:])
        self.check("EVENT_HEADER", f | dict(plan=f["plan"]._replace(last_tick=TICK+1)))

    def test_no_omitted_event_or_unaccounted_filled_suffix(self):
        self.check("EVENT_COVERAGE", fixture(SOURCE[3072:], events=(READ,)))
        self.check("EVENT_COVERAGE", fixture(SOURCE[3072:], filled=312))
        self.check("EVENT_HEADER", fixture(SOURCE[3072:], filled=300))


if __name__ == "__main__":
    result = unittest.main(exit=False).result
    if not result.wasSuccessful() or result.skipped:
        raise SystemExit(1)
    print(json.dumps(dict(passed=result.testsRun, synthetic=True,
                          status="HOLD_NOT_ARMABLE", accepted=False)))
