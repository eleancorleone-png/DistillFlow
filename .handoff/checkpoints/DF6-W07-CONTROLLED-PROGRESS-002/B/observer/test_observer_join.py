"""Offline synthetic harness. Compile cut_fixture.c first, see README."""
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
for name, pin in (
    ("nc05_release.py", "69dee2fe82017c44c58b357db34456d67971f07dea0a37de3476f198df900796"),
    ("nc05_observer_snapshot.py", "9905cb7a57466fe328b060c10f7609301b23d0632f7ffcaad2fd1960e1fc15d3"),
    ("nc05_fixed_entry.py", "8493cb799f0c1a83557836dacc06af1b5cfe6416fe73e3f1830abdd7ea1c784d"),
    ("nc05_terminal_observer_r1.h", "0f038d333c7ea9db757d0061861230c9e8bd37da517d7e911ccfb0a6676d2901"),
):
    if sha256((HERE/name).read_bytes()).hexdigest() != pin:
        raise RuntimeError("restore pinned dependencies")
from nc05_fixed_entry import _fixture, fixed_entry
from nc05_observer_snapshot import pack_snapshot
from observer_join import review, RAW_SHA, PINS

U = ct.c_uint32
T = ct.c_uint64


class Row(ct.Structure):
    _fields_ = [("pid", U), ("birth", T), ("signal", ct.c_int32), ("end", T), ("code", U)]


class Cut(ct.Structure):
    _fields_ = [("rows", Row*3), ("active", U), ("total", U), ("limited", U)]


class Pins(ct.Structure):
    _fields_ = [(n, ct.c_ubyte*32) for n in ("source", "attempt", "manifest")]


class Output(ct.Structure):
    _fields_ = [("data", ct.c_ubyte*1024)]


encode = ct.CDLL(str(HERE/"cut_fixture.so")).test_encode
encode.argtypes = [ct.c_int, ct.POINTER(Cut), ct.POINTER(Pins), ct.POINTER(Output)]
encode.restype = ct.c_size_t


class Offline(unittest.TestCase):
    def setUp(self):
        self.cut = Cut((Row*3)(Row(51, 10, 1, 20, 0), Row(52, 11, 1, 21, 0),
                               Row(53, 12, 1, 22, 0)), 0, 3, 0)
        self.pins = Pins.from_buffer_copy(bytes.fromhex("".join(_fixture()[4])))

    def sample(self, status=0):
        out = Output()
        ct.memset(ct.byref(out), 0xa5, 1024)
        n = encode(status, self.cut, self.pins, out)
        self.assertLess(n, 1024)
        self.assertEqual(bytes(out.data[n:]), bytes(1024-n))
        return bytes(out.data[:n])

    def check(self, reason, raw=None):
        self.assertEqual(review(self.sample() if raw is None else raw),
                         dict(reason=reason, disposition="HOLD_NO_EFFECT", scope="synthetic_only",
                              dispatch=False, qualified=False, retry=False, authority="NONE",
                              provenance="unverified", native="not_run"))

    def test_exact_type_excerpts(self):
        h = (HERE/"nc05_terminal_observer_r1.h").read_text()
        c = (HERE/"cut_fixture.c").read_text()
        self.assertEqual(h[h.index("enum { DF_Q04"):h.index("struct df_q04_obs_process_pin")] +
                         h[h.index("struct df_q04_obs_process_sample"):h.index("static inline uint64_t")],
                         c[c.index("enum { DF_Q04"):c.index('#include "q04_cut_bytes')])

    def test_exact_c_python_entry(self):
        raw = self.sample()
        self.assertEqual(_fixture()[3], raw)
        self.assertEqual(sha256(raw).hexdigest(), RAW_SHA)
        with patch("observer_join.fixed_entry", wraps=fixed_entry) as entry:
            self.check("exact_synthetic_cut_only", raw)
            self.assertIs(entry.call_args.args[3], raw)

    def test_non_sample_and_null(self):
        for status in [1, 2, 3, 4, 5, 99]:
            self.assertEqual(self.sample(status), b"")
        out = Output()
        for args in [(None, self.pins, out), (self.cut, None, out), (self.cut, self.pins, None)]:
            self.assertEqual(encode(0, *args), 0)

    def test_malformed_or_stale_rows_clear_output(self):
        for field, value in [("pid", 0), ("pid", 51), ("birth", 0), ("signal", 2),
                             ("signal", 0), ("end", 0)]:
            self.setUp()
            setattr(self.cut.rows[2], field, value)
            self.assertEqual(self.sample(), b"")

    def test_job_rejection(self):
        for field, value in [("active", 1), ("limited", 1), ("total", 4)]:
            self.setUp()
            setattr(self.cut, field, value)
            self.check("job_projection")
        self.cut.active = 5
        self.assertEqual(self.sample(), b"")

    def test_active_vs_signaled_259(self):
        self.cut.rows[1] = Row(52, 11, 0, 0, 0)
        row = json.loads(self.sample())["rows"][1]
        self.assertIsNone(row["exit_filetime"])
        self.assertIsNone(row["exit_code"])
        self.check("not_signaled")
        self.cut.rows[1] = Row(52, 11, 1, 21, 259)
        self.check("exit_projection")

    def test_all_pins(self):
        for pin in ("source", "attempt", "manifest"):
            self.setUp()
            arr = getattr(self.pins, pin)
            arr[0] ^= 1
            self.check("shape_or_pins")
            arr[:] = bytes(32)
            self.assertEqual(self.sample(), b"")

    def test_all_rows_and_fields(self):
        for i in range(3):
            for field in ("pid", "birth", "end", "code"):
                self.setUp()
                setattr(self.cut.rows[i], field, 101)
                self.check("process_projection" if field in ("pid", "birth") else "exit_projection")

    def test_row_reorder(self):
        self.cut.rows[0], self.cut.rows[1] = Row(52, 11, 1, 21, 0), Row(51, 10, 1, 20, 0)
        self.check("process_projection")

    def test_max_width_projection(self):
        m, t = 2**32-1, 2**64-1
        self.cut = Cut((Row*3)(*(Row(m-i, t-i, 1, t, m) for i in range(3))), m, m, m)
        raw = self.sample()
        self.assertEqual(pack_snapshot(raw, PINS)[0], "HOLD_REVIEW_ONLY")
        self.assertEqual(json.loads(raw)["rows"][0]["exit_code"], m)
        self.check("job_projection", raw)

    def test_noncanonical_and_duplicate(self):
        raw = self.sample()
        self.check("bytes_or_envelope", b" " + raw)
        for bad in [bytearray(raw), b"", raw.replace(b'"pid":51', b'"pid":51,"pid":51'),
                    bytes(4097), b"\xff"]:
            self.check("shape_or_pins", bad)

    def test_fail_closed_bridge_output(self):
        with patch("observer_join.fixed_entry", return_value={**fixed_entry(*_fixture()[:4]),
                                                             "dispatch": True}):
            self.check("entry_mismatch")
        with patch("observer_join.pack_snapshot", return_value=("HOLD_REVIEW_ONLY", b"x")):
            self.check("bytes_or_envelope")

