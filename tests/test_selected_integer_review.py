import io
import json
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from distillflow import selected_integer_review as review


_BASE = b"def adjust(x, y):\n    return x // y\n"
_CANDIDATE = b"def adjust(x, y):\n    return (x - 1) // y\n"
_POLICY = {
    "schema": "DF-INTEGER-REVIEW/1",
    "target": "adjust",
    "signature": ["x", "y"],
    "cases": [{"inputs": [-6, 3], "expected": -3}, {"inputs": [4, 3], "expected": 1}],
}


class SelectedIntegerReviewTest(TestCase):
    def run_case(self, baseline=_BASE, candidate=_CANDIDATE, raw_policy=None, changes=()):
        if raw_policy is None:
            raw_policy = json.dumps(_POLICY).encode()
        materials = {"baseline": baseline, "candidate": candidate, "policy": raw_policy}
        args = []
        for role, data in materials.items():
            args += ["--" + role, "/" + role, "--" + role + "-sha256", review.digest(data)]
        args.extend(changes)

        def read(path, pin, _root, limit):
            material = materials[path[1:]]
            if review.digest(material) != pin or len(material) > limit:
                raise ValueError("test read")
            return material

        binary = io.BytesIO()
        with patch.object(review, "_read_pinned", side_effect=read), \
                patch("sys.stdout", SimpleNamespace(buffer=binary)):
            rc = review.main(args, installed_root=Path("/installed"))
        return rc, json.loads(binary.getvalue())

    def test_complete_matches_and_completed_mismatch_are_distinct(self):
        rc, result = self.run_case()
        self.assertEqual((rc, result["status"]), (0, "CANDIDATE_MATCHED"))
        self.assertEqual(result["baseline"]["totals"], {"matched": 1, "mismatch": 1})
        self.assertEqual(result["candidate"]["totals"], {"matched": 2, "mismatch": 0})
        self.assertEqual(result["cases"][0], {
            "number": 1, "expected": -3,
            "baseline": {"actual": -2, "status": "mismatch"},
            "candidate": {"actual": -3, "status": "matched"},
        })
        rc, result = self.run_case(candidate=_BASE)
        self.assertEqual((rc, result["status"]), (3, "CANDIDATE_MISMATCH"))
        self.assertEqual(len(result["cases"]), 2)
        self.assertIs(result["execution_eligible"], False)

    def test_failure_is_redacted_and_never_yields_partial_rows(self):
        for body in (b"return x // (x - 4)", b"return x + 18446744073709551615",
                     b"return int(x)", b"return x.real", b"return x ** 2",
                     b"return " + b"(-" * 21 + b"x" + b")" * 21):
            with self.subTest(body=body):
                rc, row = self.run_case(candidate=b"def adjust(x, y):\n    " + body + b"\n")
                self.assertEqual((rc, row), (2, review._HOLD))

    def test_policy_shape_integer_and_case_bounds(self):
        for raw in [
            b'{"schema":"DF-INTEGER-REVIEW/1","schema":"DF-INTEGER-REVIEW/1"}',
            b" " * 4097,
            json.dumps(dict(_POLICY, signature=["y", "x"])).encode(),
            json.dumps(dict(_POLICY, target="other")).encode(),
            json.dumps(dict(_POLICY, callable="none")).encode(),
            json.dumps(dict(_POLICY, cases=_POLICY["cases"] * 2)).encode(),
            json.dumps(dict(_POLICY, cases=[{"inputs": [i, 3], "expected": 1}
                                            for i in range(17)])).encode(),
            *[json.dumps(dict(_POLICY, cases=[{"inputs": [value, 3], "expected": 1}])).encode()
              for value in (True, 1.0, float("inf"), 2**64)],
        ]:
            with self.subTest(raw=raw[:100]):
                self.assertEqual(self.run_case(raw_policy=raw), (2, review._HOLD))
        self.assertEqual(self.run_case(changes=("--baseline-sha256", "0" * 64)), (2, review._HOLD))
