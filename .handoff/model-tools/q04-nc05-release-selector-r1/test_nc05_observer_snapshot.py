"""Offline only; python -B -m unittest -v test_nc05_observer_snapshot."""
import base64
import copy
from hashlib import sha256
import json
import unittest

from nc05_observer_snapshot import INPUT_SCHEMA, LIMIT, PIN_FIELDS, pack_snapshot

PINS = ("a" * 64, "b" * 64, "c" * 64)


def seed():
    return {
        "schema": INPUT_SCHEMA,
        "pins": dict(zip(PIN_FIELDS, PINS)),
        "job": {"active": 0, "total": 3, "limit_terminated": 0},
        "rows": [
            {"pid": i + 20, "creation_filetime": f"{i + 10:016x}",
             "signaled": True, "exit_filetime": f"{i + 100:016x}", "exit_code": 0}
            for i in range(3)
        ],
    }


def encode(x):
    return json.dumps(x, separators=(",", ":")).encode("ascii")


class TestObserverSnapshot(unittest.TestCase):
    def opens(self, raw):
        status, blob = pack_snapshot(raw, PINS)
        self.assertEqual("HOLD_REVIEW_ONLY", status)
        self.assertEqual((status, blob), pack_snapshot(raw, PINS))
        env = json.loads(blob)
        self.assertEqual("HOLD_NO_EFFECT", env["disposition"])
        self.assertEqual("observations", env["for_role"])
        self.assertEqual(dict(zip(PIN_FIELDS, PINS)), env["pins"])
        self.assertEqual(raw, base64.b64decode(env["snapshot_b64"], validate=True))
        self.assertEqual(sha256(raw).hexdigest(), env["snapshot_sha256"])
        self.assertNotIn("events", env)
        self.assertNotIn("principal", env)
        self.assertNotIn("verification", env)
        return env

    def test_terminal_shape_is_only_candidate(self):
        self.opens(encode(seed()))

    def test_preserve_original_whitespace(self):
        raw = encode(seed())
        a = self.opens(raw)
        b = self.opens(b" \n" + raw + b"\n")
        self.assertNotEqual(a["snapshot_sha256"], b["snapshot_sha256"])

    def test_live_snapshot_is_not_terminal_proof(self):
        value = seed()
        value["job"]["active"] = 1
        value["rows"][0].update(signaled=False, exit_filetime=None, exit_code=None)
        self.opens(encode(value))

    def test_no_job_membership_inference(self):
        value = seed()
        # Independently held rows are not a membership roster.
        value["job"]["total"] = 4
        self.opens(encode(value))

    def test_unsigned_exit_code_259_is_signal_disambiguated(self):
        value = seed()
        value["rows"][2]["exit_code"] = 259
        self.opens(encode(value))

    def test_no_input_from_mutable_or_unbound_pins(self):
        for bad in (None, [], list(PINS), ("a" * 64, None, "c" * 64), PINS[:2],
                    ("0" * 64, *PINS[1:]), ("d" * 64, *PINS[1:])):
            with self.subTest(bad=bad):
                self.assertEqual(("HOLD_INPUT", None), pack_snapshot(encode(seed()), bad))

    def test_each_changed_pin_is_held(self):
        for key in PIN_FIELDS:
            value = seed()
            value["pins"][key] = "d" * 64
            with self.subTest(key=key):
                self.assertEqual(("HOLD_INPUT", None), pack_snapshot(encode(value), PINS))

    def test_no_duplicates_nested_or_at_root(self):
        raw = encode(seed())
        for data in (raw.replace(b'"active":0', b'"active":0,"active":0', 1),
                     raw.replace(b'"schema":', b'"schema":"wrong","schema":', 1)):
            self.assertEqual(("HOLD_INPUT", None), pack_snapshot(data, PINS))

    def test_wrong_size_and_encoding(self):
        for data in (b"", b"\xff", bytearray(encode(seed())), b" " * (LIMIT + 1)):
            self.assertEqual(("HOLD_INPUT", None), pack_snapshot(data, PINS))

    def test_no_history_claims(self):
        for key in ("principal", "authority", "observations", "clock", "reap", "native"):
            value = seed()
            value[key] = "unbound"
            with self.subTest(key=key):
                self.assertEqual(("HOLD_INPUT", None), pack_snapshot(encode(value), PINS))

    def test_process_types_and_bounds(self):
        for delta in ({"pid": 0}, {"pid": True}, {"pid": 2**32},
                      {"creation_filetime": "0" * 16}, {"creation_filetime": 10},
                      {"signaled": 1}, {"signaled": False},
                      {"signaled": True, "exit_filetime": None}, {"exit_code": -1}):
            value = seed()
            value["rows"][0].update(delta)
            with self.subTest(delta=delta):
                self.assertEqual(("HOLD_INPUT", None), pack_snapshot(encode(value), PINS))

    def test_pids_unique_and_count_exact(self):
        value = seed()
        value["rows"][0]["pid"] = value["rows"][1]["pid"]
        self.assertEqual(("HOLD_INPUT", None), pack_snapshot(encode(value), PINS))
        value = seed()
        value["rows"].pop()
        self.assertEqual(("HOLD_INPUT", None), pack_snapshot(encode(value), PINS))

    def test_job_counts_strict(self):
        for delta in ({"active": 4}, {"limit_terminated": 4}, {"total": 2**32},
                      {"active": False}, {"active": 1.0}):
            value = seed()
            value["job"].update(delta)
            with self.subTest(delta=delta):
                self.assertEqual(("HOLD_INPUT", None), pack_snapshot(encode(value), PINS))

    def test_shim_neither_claims_evidence_nor_archives(self):
        value = seed()
        env = self.opens(encode(copy.deepcopy(value)))
        self.assertEqual(
            {"schema", "disposition", "for_role", "sample_type", "pins", "snapshot_b64",
             "snapshot_sha256", "requires"}, set(env))
        self.assertEqual(4, len(env["requires"]))
