"""Fixed synthetic contract checks; private seams permit exact boundary probes."""

from dataclasses import replace
import unittest

from distillflow import pure_integer_data as component


class IntSubclass(int):
    pass


class TupleSubclass(tuple):
    pass


class BytesSubclass(bytes):
    pass


def _source(expression):
    return ("def f(x):\n    return " + expression + "\n").encode("ascii")


def _balanced(leaves):
    if len(leaves) == 1:
        return leaves[0]
    middle = len(leaves) // 2
    return "(" + _balanced(leaves[:middle]) + " + " + _balanced(leaves[middle:]) + ")"


class PureIntegerDataTests(unittest.TestCase):
    def _result(self, expression, value=1):
        tree = component._prepare(_source(expression), "f", ("x",))
        return component._evaluate(tree, ("x",), (value,))

    def test_fixed_fixtures_keep_actual_and_expectation_separate(self):
        for fixture_id, expected in (
            ("scale", (((4,), 10, 10, "matched", None),
                       ((5,), 12, 13, "mismatch", None))),
            ("floor_shift", (((7, 3), -3, -3, "matched", None),
                             ((8, 3), -2, -3, "mismatch", None),
                             ((1, 0), 0, None, "rejected", "division_by_zero"))),
        ):
            with self.subTest(fixture=fixture_id):
                actual = component.review_fixture(fixture_id)
                self.assertEqual(tuple((r.inputs, r.expected, r.actual, r.status, r.reason)
                                       for r in actual), expected)
        for forbidden in ("unreviewed", b"scale", True):
            with self.assertRaisesRegex(component.FixtureRejected, "^unknown_fixture$"):
                component.review_fixture(forbidden)

    def test_pins_reject_change_before_parse(self):
        fixture = component._FIXTURES["scale"]
        component._verify_pins("scale", fixture)
        with self.assertRaisesRegex(component.FixtureRejected, "^source_pin$"):
            component._verify_pins("scale", replace(fixture, source=b"def scale(x):\n    return x\n"))
        for modified in (
            replace(fixture, target="other"),
            replace(fixture, signature=("y",)),
            replace(fixture, cases=fixture.cases[::-1]),
            replace(fixture, cases=(((4,), 11), ((5,), 12))),
            replace(fixture, fixture_pin="0" * 64),
            replace(fixture, source=b"def scale(x):\n    return x\n",
                    source_pin=component.digest(b"def scale(x):\n    return x\n")),
        ):
            with self.assertRaisesRegex(component.FixtureRejected, "^fixture_pin$"):
                component._verify_pins("scale", modified)
        with self.assertRaisesRegex(component.FixtureRejected, "^fixture_pin$"):
            component._verify_pins("other", fixture)

    def test_source_byte_encoding_and_size(self):
        base = _source("x")
        exact = base[:-1] + b" " * (1024 - len(base)) + b"\n"
        component._prepare(exact, "f", ("x",))
        for source in (b"", exact + b"\n", base.decode("ascii"),
                       bytearray(base), BytesSubclass(base)):
            with self.assertRaisesRegex(component.FixtureRejected, "^source_limit$"):
                component._prepare(source, "f", ("x",))
        for source in (b"\xef\xbb\xbf" + base, b"\x00" + base, base + b"\xc3\xa9"):
            with self.assertRaisesRegex(component.FixtureRejected, "^source_encoding$"):
                component._prepare(source, "f", ("x",))
        for source in (b"# coding: ascii\n" + base, base.rstrip() + b" # note\n"):
            with self.assertRaisesRegex(component.FixtureRejected, "^token$"):
                component._prepare(source, "f", ("x",))

    def test_decimal_and_exact_signed_magnitude_boundaries(self):
        max_value = (1 << 64) - 1
        for expression, expected in ((str(max_value), max_value), ("-" + str(max_value), -max_value),
                                     ("+x", max_value), ("-x", -max_value), ("-0", 0)):
            self.assertEqual(self._result(expression, max_value), expected)
        with self.assertRaisesRegex(component.FixtureRejected, "^integer_range$"):
            self._result(str(max_value + 1))
        for expression in ("123456789012345678901", "1_000", "0x12", "0o12",
                           "0b10", "1.0", "1j", "1e1"):
            with self.subTest(expression=expression):
                with self.assertRaisesRegex(component.FixtureRejected, "^decimal_literal$"):
                    self._result(expression)

    def test_types_arity_and_names(self):
        expression = component._prepare(_source("x"), "f", ("x",))
        for args, reason in (
            ([1], "input_container"), (TupleSubclass((1,)), "input_container"),
            ((1, 2, 3, 4, 5), "input_container"), ((), "input_arity"),
            ((1, 2), "input_arity"), ((True,), "integer_type"),
            ((1.0,), "integer_type"), ((IntSubclass(1),), "integer_type"),
            ((1 << 64,), "integer_range"), ((-(1 << 64),), "integer_range"),
        ):
            with self.subTest(args=args, reason=reason):
                with self.assertRaisesRegex(component.FixtureRejected, "^" + reason + "$"):
                    component._evaluate(expression, ("x",), args)
        sig = ("a" * 32, "b", "c", "d")
        target = "z" * 32
        source = ("def " + target + "(" + ", ".join(sig) + "):\n    return d\n").encode("ascii")
        fixture = replace(component._FIXTURES["scale"], source=source, target=target,
                          signature=sig, cases=(((1, 2, 3, 4), 4),),
                          source_pin=component.digest(source))
        with self.assertRaisesRegex(component.FixtureRejected, "^fixture_pin$"):
            component._verify_pins("scale", fixture)
        tree = component._prepare(source, target, sig)
        self.assertEqual(component._evaluate(tree, sig, (1, 2, 3, 4)), 4)
        for changed in (replace(fixture, target=target + "z"),
                        replace(fixture, signature=("a" * 33,) + sig[1:]),
                        replace(fixture, signature=("a", "a", "c", "d")),
                        replace(fixture, signature=sig + ("e",))):
            with self.assertRaisesRegex(component.FixtureRejected, "^signature$"):
                component._verify_pins("scale", changed)

    def test_shape_is_positive_whitelist(self):
        bad_sources = (
            b"def other(x):\n    return x\n",
            b"async def f(x):\n    return x\n",
            b"@fixture\ndef f(x):\n    return x\n",
            b"def f(x: int):\n    return x\n",
            b"def f(x) -> int:\n    return x\n",
            b"def f(x=1):\n    return x\n",
            b"def f(x, /):\n    return x\n",
            b"def f(*, x):\n    return x\n",
            b"def f(*x):\n    return 1\n",
            b"def f(**x):\n    return 1\n",
            b"def f(x):\n    return\n",
            b"def f(x):\n    pass\n    return x\n",
            b"def f(x):\n    return x\npass\n",
        )
        for source in bad_sources:
            with self.subTest(source=source), self.assertRaises(component.FixtureRejected):
                component._prepare(source, "f", ("x",))
        for expression in ("True", "None", "y", "[x]", "(x,)", "x.real", "x(1)", "x / 2",
                           "x % 2", "x ** 2", "~x", "x if x else 1", "x == x"):
            with self.subTest(expression=expression), self.assertRaises(component.FixtureRejected):
                component._prepare(_source(expression), "f", ("x",))

    def test_arithmetic_bounds_mean_intermediate_not_just_final(self):
        max_value = (1 << 64) - 1
        for expression, value, expected in (
            ("x + 0", max_value, max_value), ("x - 0", -max_value, -max_value),
            ("x - x", -max_value, 0), ("x * -1", -max_value, max_value),
            ("x * 0", -max_value, 0), ("0 * x", max_value, 0),
            ("x // -1", -max_value, max_value), ("x // 3", -7, -3),
            ("x // -3", 7, -3), ("x // -3", -7, 2),
        ):
            with self.subTest(expression=expression, value=value):
                self.assertEqual(self._result(expression, value), expected)
        for expression, value in (
            ("(x + 1) - 1", max_value), ("x + -1", -max_value),
            ("x - -1", max_value), ("x - 1", -max_value),
            ("x * 2", max_value), ("x * -2", -max_value),
        ):
            with self.subTest(expression=expression, value=value):
                with self.assertRaisesRegex(component.FixtureRejected, "^integer_range$"):
                    self._result(expression, value)
        with self.assertRaisesRegex(component.FixtureRejected, "^division_by_zero$"):
            self._result("x // 0", max_value)

    def test_tree_and_operation_budgets_are_separate(self):
        self.assertEqual(self._result("+" * 12 + "x"), 1)
        with self.assertRaisesRegex(component.FixtureRejected, "^depth_budget$"):
            self._result("+" * 13 + "x")
        self.assertEqual(self._result(_balanced(["1"] * 17)), 17)
        with self.assertRaisesRegex(component.FixtureRejected, "^operation_budget$"):
            self._result(_balanced(["1"] * 18))
        self.assertEqual(self._result(_balanced(["x"] * 10 + ["1"] * 7)), 17)
        with self.assertRaisesRegex(component.FixtureRejected, "^node_budget$"):
            self._result(_balanced(["x"] * 11 + ["1"] * 6))

    def test_reject_even_unreached_disallowed_expression_before_evaluation(self):
        with self.assertRaisesRegex(component.FixtureRejected, "^expression$"):
            self._result("(x // 0) + x.real")
        with self.assertRaisesRegex(component.FixtureRejected, "^parse$"):
            self._result("x + ")


if __name__ == "__main__":
    unittest.main()
