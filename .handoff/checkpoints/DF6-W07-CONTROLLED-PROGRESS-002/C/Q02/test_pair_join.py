"""Q02 projection regression. No OS state or external inputs."""
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[3] / "model-tools" /
                 "w07-offline-parallel-20261212-r1" / "q02")]
from q02_intake import digest, FIELDS
from pair_join import compare_projections
from stream_r1 import commitment


class Pair(unittest.TestCase):
    def setUp(self):
        self.raw = b"xxxxxxxx"
        m = {k:digest(k.encode()) for k in FIELDS}
        m.update(schema="Q02.sealed_refs.v1", payload=digest(self.raw))
        self.pin = json.dumps(m, sort_keys=True, separators=(",", ":")).encode()
        self.t = 2**53+1
        self.layout = [(0, 4, self.t, 1, 3), (4, 4, self.t-1, 1, 3)]
        self.ctx = dict(attempt=m["attempt"], generation=m["generation"],
                        original_sha256=m["payload"], intent_sha256=digest(self.pin))
        self.expected = self.project(self.layout)

    def project(self, layout):
        return commitment(self.ctx, [("buffer", i, qpc, header, filled, self.raw[pos:pos+size])
                                     for i, (pos, size, qpc, header, filled) in enumerate(layout)])

    def check(self, why, **changes):
        params = dict(manifest=self.pin, pin=self.pin, sealed=self.raw, readback=self.raw,
                      seal_layout=self.layout, read_layout=self.layout[:],
                      seal_digest=self.expected, read_digest=self.expected)
        params.update(changes)
        result = compare_projections(**params)
        self.assertEqual(result["reason"], why)
        for k in ("arm","authenticated","accepted","retry"):
            self.assertIs(result[k], False)
        self.assertEqual(result["gate"], "HOLD_NOT_ARMABLE")
        self.assertEqual(result["stopEffect"], "UNVERIFIED")
        return result

    def test_consistent_unsorted_qpc(self):
        out = self.check("SYNTHETIC_BOTH_LAYOUTS_ONLY")
        self.assertEqual(out["stream"], self.expected)
        self.assertEqual(out["count"], 2)

    def test_different_extents_same_full_bytes_and_stream(self):
        other = [(0, 3, self.t, 1, 3), (3, 5, self.t-1, 1, 3)]
        self.assertEqual(self.project(other), self.expected)
        self.check("LAYOUT_CONFLICT", read_layout=other)

    def test_readback_qpc_precision_drift(self):
        other = [(0, 4, self.t-1, 1, 3), self.layout[1]]
        self.assertEqual(self.check("STREAM", read_layout=other)["side"], "READBACK")

    def test_missing_and_incomplete_views(self):
        self.assertEqual(self.check("LAYOUT", seal_layout=None)["side"], "SEAL")
        self.assertEqual(self.check("LAYOUT", read_layout=[])["side"], "READBACK")
        self.assertEqual(self.check("COVERAGE", read_layout=self.layout[:1])["side"], "READBACK")

    def test_payload_not_just_filled_bytes(self):
        self.check("BYTE_MISMATCH", readback=self.raw[:-1]+b"Q")

    def test_both_digests_required(self):
        self.assertEqual(self.check("STREAM", seal_digest=None)["side"], "SEAL")
        self.assertEqual(self.check("STREAM", read_digest=digest(b"other"))["side"], "READBACK")

    def test_rejects_bool_and_oversized_layout(self):
        self.check("LAYOUT", read_layout=[(False, 4, self.t, 1, 3), self.layout[1]])
        self.check("LAYOUT", seal_layout=self.layout*129)


if __name__ == "__main__":
    result = unittest.main(exit=False).result
    if not result.wasSuccessful() or result.skipped:
        raise SystemExit(1)
    print(json.dumps(dict(passed=result.testsRun, synthetic=True,
                          status="HOLD_NOT_ARMABLE", accepted=False)))
