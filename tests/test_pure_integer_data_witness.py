"""Independent, fixed public component witness (not installed or transaction proof)."""

import ast
import json
from pathlib import Path
import unittest

from distillflow.pure_integer_data import FixtureRejected, review_fixture


# Literals authored independently of evaluator internals and its pinned policy.
ORACLE = (
    ("scale", (
        ((4,), 10, 10, "matched", None),
        ((5,), 12, 13, "mismatch", None),
    )),
    ("floor_shift", (
        ((7, 3), -3, -3, "matched", None),
        ((8, 3), -2, -3, "mismatch", None),
        ((1, 0), 0, None, "rejected", "division_by_zero"),
    )),
)


class PureIntegerDataWitness(unittest.TestCase):
    def test_fixed_typed_oracle(self):
        receipt = []
        for fixture_id, expected in ORACLE:
            with self.subTest(fixture=fixture_id):
                observations = review_fixture(fixture_id)
                self.assertIs(type(observations), tuple)
                self.assertEqual(len(observations), len(expected))
                rows = []
                for item, oracle_row in zip(observations, expected):
                    row = (item.inputs, item.expected, item.actual,
                           item.status, item.reason)
                    self.assertIs(type(item.inputs), tuple)
                    for value in item.inputs:
                        self.assertIs(type(value), int)
                    self.assertIs(type(item.expected), int)
                    self.assertIs(type(item.actual), type(oracle_row[2]))
                    self.assertIs(type(item.status), str)
                    self.assertIs(type(item.reason), type(oracle_row[4]))
                    self.assertEqual(row, oracle_row)
                    rows.append(row)
                receipt.append((fixture_id, rows))
        with self.assertRaises(FixtureRejected):
            review_fixture("not_in_fixed_registry")
        print("FIXED_TYPED_COMPONENT_OBSERVATIONS " +
              json.dumps(receipt, ensure_ascii=True, separators=(",", ":")),
              flush=True)

    def test_static_component_boundary(self):
        path = Path(__file__).resolve().parents[1] / "distillflow" / "pure_integer_data.py"
        module = ast.parse(path.read_text(encoding="utf-8"))
        stdlib = {"ast", "dataclasses", "io", "re", "tokenize", "types"}
        blocked = {"eval", "exec", "compile", "open", "__import__", "getattr",
                   "setattr", "delattr", "globals", "locals", "input",
                   "system", "popen", "spawn", "write", "writelines",
                   "write_bytes", "write_text", "read_bytes", "read_text",
                   "send", "sendall", "connect", "unlink", "mkdir",
                   "subprocess", "importlib", "patch_test_policy",
                   "patch_transaction"}
        for node in ast.walk(module):
            if isinstance(node, ast.Import):
                self.assertTrue(all(alias.name in stdlib for alias in node.names))
            elif isinstance(node, ast.ImportFrom):
                if node.level == 0:
                    self.assertIn(node.module, stdlib)
                else:
                    self.assertEqual((node.level, node.module), (1, "state"))
                    self.assertLessEqual({alias.name for alias in node.names},
                                         {"canonical", "digest"})
            elif isinstance(node, ast.Name):
                self.assertNotIn(node.id, blocked)
            elif isinstance(node, ast.Attribute):
                if node.attr == "compile":
                    # Compiling the constant lexical regex is not compiling source.
                    self.assertIsInstance(node.value, ast.Name)
                    self.assertEqual(node.value.id, "re")
                else:
                    self.assertNotIn(node.attr, blocked)
