import ctypes as C
import sys
import unittest

from q04_held_primary_probe import (
    _Hold, _observe, _SidAttr, _sid_in_buffer, observe_held_process, Pin, Result,
)

SID = b"\x01\x02" + b"\x00" * 5 + b"\x05" + bytes(8)
SID2 = SID[:-1] + b"\x01"
KEY = (1, (20, 0), (21, 0), (22, 0))
SAMPLE = (KEY, SID, 9, 0, 0x2000)
PROBE = Pin(11, 129000000000000000, 9, SID)
HELD = 250


class Api:
    def __init__(self):
        self.events = []
        self.open_count = 0
        self.proc = [((PROBE.pid, PROBE.birth_filetime))] * 3
        self.samples = [SAMPLE] * 2
        self.same_value = True
        self.error_open = 0
        self.error_sample = 0
        self.close_errors = set()
        self.token_numbers = [800, 801]

    def process(self, h):
        self.events.append(("process", h))
        return self.proc.pop(0)

    def open(self, h, access):
        self.events.append(("open", h, access))
        self.open_count += 1
        if self.open_count == self.error_open:
            raise _Hold("open_token", 5)
        return self.token_numbers[self.open_count - 1]

    def sample(self, h):
        self.events.append(("sample", h))
        if h == self.error_sample:
            raise _Hold("token_information", 87)
        return self.samples.pop(0)

    def same(self, a, b):
        self.events.append(("same", a, b))
        return self.same_value

    def close(self, h):
        self.events.append(("close", h))
        if h in self.close_errors:
            raise _Hold("close_token", 6)


class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.api = Api()

    def runprobe(self, h=HELD, pin=PROBE):
        return _observe(h, pin, self.api)

    def test_pins_and_access(self):
        self.assertEqual(self.runprobe(), Result("sampled_association_match"))
        self.assertEqual(self.api.events, [
            ("process", HELD), ("open", HELD, 8), ("sample", 800), ("process", HELD),
            ("open", HELD, 8), ("sample", 801), ("same", 800, 801),
            ("process", HELD), ("close", 801), ("close", 800),
        ])

    def test_reject_pseudo_null_and_invalid(self):
        for v in (True, 0, -1, (1 << 64) - 1, (1 << 64) - 6, None):
            with self.subTest(v=v):
                self.assertEqual(self.runprobe(v).status, "bad_input")
        self.assertFalse(self.api.events)

    def test_requires_well_formed_pin(self):
        for p in (Pin(11, 90, 9, b""), Pin(11, 90, 0, SID), Pin(0, 90, 9, SID)):
            self.assertEqual(self.runprobe(pin=p).status, "bad_input")
        self.assertFalse(self.api.events)

    def test_initially_dead(self):
        self.api.proc[0] = None
        self.assertEqual(self.runprobe().status, "process_not_live")
        self.assertEqual(self.api.events, [("process", HELD)])

    def test_birth_pins_held_object(self):
        self.api.proc[0] = PROBE.pid, PROBE.birth_filetime - 1
        self.assertEqual(self.runprobe().status, "process_pin_mismatch")

    def test_bind_must_remain_current_at_final_cut(self):
        self.api.proc[-1] = None
        self.assertEqual(self.runprobe().status, "process_not_live")
        self.assertEqual(self.api.events[-2:], [("close", 801), ("close", 800)])

    def test_no_retry_on_access_denied(self):
        self.api.error_open = 1
        self.assertEqual(self.runprobe(), Result("access_denied", "open_token", 5))
        self.assertEqual(self.api.open_count, 1)

    def test_query_failure_closes_opened_handle(self):
        self.api.error_sample = 800
        self.assertEqual(self.runprobe(), Result("read_unknown", "token_information", 87))
        self.assertEqual(self.api.events[-1], ("close", 800))

    def test_second_open_failure_closes_first_only(self):
        self.api.error_open = 2
        self.assertEqual(self.runprobe(), Result("access_denied", "open_token", 5))
        self.assertEqual(self.api.events[-1], ("close", 800))

    def test_impersonation_token_is_not_primary(self):
        self.api.samples[0] = ((2,) + KEY[1:],) + SAMPLE[1:]
        self.assertEqual(self.runprobe().status, "not_primary")
        self.assertEqual(self.api.events[-1], ("close", 800))

    def test_wrong_role_sid(self):
        self.api.samples[0] = (KEY, SID2) + SAMPLE[2:]
        self.assertEqual(self.runprobe().status, "user_sid_mismatch")

    def test_wrong_session(self):
        self.api.samples[0] = SAMPLE[:2] + (8,) + SAMPLE[3:]
        self.assertEqual(self.runprobe().status, "session_mismatch")

    def test_elevated_ordinary_control(self):
        self.api.samples[0] = SAMPLE[:3] + (1, 0x2000)
        self.assertEqual(self.runprobe().status, "elevation_or_integrity_mismatch")

    def test_wrong_integrity(self):
        self.api.samples[0] = SAMPLE[:3] + (0, 0x3000)
        self.assertEqual(self.runprobe().status, "elevation_or_integrity_mismatch")

    def test_comparison_false_means_not_confirmed(self):
        self.api.same_value = False
        self.assertEqual(self.runprobe().status, "token_object_not_confirmed")

    def test_modified_id_changed(self):
        self.api.samples[1] = ((KEY[:3] + ((23, 0),)),) + SAMPLE[1:]
        self.assertEqual(self.runprobe().status, "token_state_changed")

    def test_duplicate_slot_not_two_reads(self):
        self.api.token_numbers[1] = self.api.token_numbers[0]
        self.assertEqual(self.runprobe().status, "token_handle_reused")
        self.assertEqual([e for e in self.api.events if e[0] == "close"], [("close", 800)])

    def test_incomplete_close_overrides_result(self):
        self.api.close_errors.add(801)
        self.assertEqual(self.runprobe(), Result(
            "cleanup_unknown", "close_token", 6, "sampled_association_match"))
        self.assertEqual(self.api.events[-2:], [("close", 801), ("close", 800)])

    def test_sid_buffer_produces_exact_bytes(self):
        buf = (C.c_ubyte * 256)()
        offset = C.sizeof(_SidAttr)
        _SidAttr.from_buffer(buf).pointer = C.addressof(buf) + offset
        buf[offset:offset + len(SID)] = SID
        self.assertEqual(_sid_in_buffer(buf, offset + len(SID)), SID)

    def test_sid_buffer_rejects_outside_and_short(self):
        buf = (C.c_ubyte * 256)()
        offset = C.sizeof(_SidAttr)
        _SidAttr.from_buffer(buf).pointer = C.addressof(buf) + 300
        with self.assertRaisesRegex(_Hold, "token_sid_pointer"):
            _sid_in_buffer(buf, offset + len(SID))
        _SidAttr.from_buffer(buf).pointer = C.addressof(buf) + offset
        buf[offset:offset + len(SID)] = SID
        with self.assertRaisesRegex(_Hold, "token_sid_size"):
            _sid_in_buffer(buf, offset + len(SID) - 1)
        with self.assertRaisesRegex(_Hold, "token_sid_buffer"):
            _sid_in_buffer(buf, 257)

    @unittest.skipIf(sys.platform == "win32", "not a Windows execution suite")
    def test_real_entry_is_inert_outside_windows(self):
        self.assertEqual(observe_held_process(HELD, PROBE).status, "platform_unavailable")
