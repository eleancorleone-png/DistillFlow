"""Independent wire/Budget reference, not execution of the C/Win32 client."""
import pathlib
import re
import unittest

SOURCE = pathlib.Path(__file__).with_name("nc05_ipc_wire_r1.h").read_text(encoding="ascii")
VALUES = dict(re.findall(r"\bDF_NC05_IPC_(\w+)_R1\s*=\s*(\d+)\b", SOURCE))
MARKS = {
    key: value.encode("ascii")
    for key, value in re.findall(r'#define DF_NC05_IPC_(\w+)_MARK_R1\s+"([^"]+)"', SOURCE)
}


class ContractTest(unittest.TestCase):
    def test_field_offsets(self):
        self.assertEqual(
            [int(VALUES[key]) for key in ("RELEASE_OFF", "ATTEMPT_OFF", "REGISTRATION_OFF", "OBSERVER_OFF", "FIXTURE_OFF")],
            [8, 40, 72, 104, 136],
        )

    def test_markers_and_sizes(self):
        self.assertEqual(MARKS, {"REQUEST": b"NC05REQ1", "HOLD": b"NC05HLD1", "ACK": b"NC05ACK1"})
        self.assertEqual({k: int(VALUES[k]) for k in ("MAGIC_SIZE", "PIN_SIZE", "REQUEST_SIZE", "RESPONSE_SIZE", "LOCAL_BUDGET_MS")},
                         {"MAGIC_SIZE": 8, "PIN_SIZE": 32, "REQUEST_SIZE": 168, "RESPONSE_SIZE": 8, "LOCAL_BUDGET_MS": 2000})

    def test_distinct_binary_pin_vector(self):
        raw = MARKS["REQUEST"] + bytes(range(1, 161))
        self.assertEqual(len(raw), int(VALUES["REQUEST_SIZE"]))
        for i, name in enumerate(("RELEASE_OFF", "ATTEMPT_OFF", "REGISTRATION_OFF", "OBSERVER_OFF", "FIXTURE_OFF")):
            offset = int(VALUES[name])
            self.assertEqual(raw[offset:offset + 32], bytes(range(1 + i * 32, 33 + i * 32)))

    def test_responses_are_exact_frames_not_prefixes(self):
        permitted = {MARKS["HOLD"], MARKS["ACK"]}
        self.assertIn(b"NC05ACK1", permitted)
        self.assertIn(b"NC05HLD1", permitted)
        self.assertNotIn(b"NC05ACK", permitted)
        self.assertNotIn(b"NC05ACK1\x00", permitted)
        self.assertNotIn(b"NC05ACK0", permitted)
        self.assertNotIn(b"NC05REQ1", permitted)

    def test_shorter_lease_never_extends_cap(self):
        deadline = lambda start, lease: min(start + int(VALUES["LOCAL_BUDGET_MS"]), lease)
        self.assertEqual([deadline(1000, n) for n in (1000, 1001, 2999, 3000, 3001, 6000)],
                         [1000, 1001, 2999, 3000, 3000, 3000])


if __name__ == "__main__":
    unittest.main()
