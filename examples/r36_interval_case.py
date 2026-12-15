"""Predeclared R36 integration fixture; never executes provider-generated code."""
from __future__ import annotations

import ast

FILES = {
    "intervals.py": """from policy import closed_width

def span_units(start, end):
    if type(start) is not int or type(end) is not int:
        raise TypeError("integer endpoints required")
    if end < start:
        raise ValueError("reversed interval")
    return end - start

def ticket_label(amount):
    return "units=" + str(amount)
""",
    "policy.py": """def closed_width(start, end):
    return end - start + 1
""",
    "archive.py": """PREFIX = "records"

def archive_label(year):
    return PREFIX + "-" + str(year)
""",
    "formatting.py": """SUFFIX = " units"

def show_units(quantity):
    return str(quantity) + SUFFIX
""",
}
TARGET = "intervals.py"
SYMBOL = "span_units"
TASK = (
    "Fix the one bug in intervals.py span_units: valid integer intervals count "
    "both endpoints. Use the existing imported closed_width(start, end) policy "
    "as the final return value. Keep both existing validation branches, all "
    "other functions, imports and formatting unchanged. Change only the return "
    "line within span_units."
)
SETTINGS = dict(model="deepseek-flash", max_tokens=1200, thinking=True)
ARM_ORDER = ("original", "candidate")
REQUIRED = ("policy.py",)
ORACLE = "single final return delegates to approved policy; exact unchanged non-target bytes"
BASE = FILES[TARGET].encode("utf-8")
EXPECTED = BASE.replace(b"    return end - start\n", b"    return closed_width(start, end)\n", 1)


def assess(proposed):
    """Independent strict fixture oracle: check bytes and authored policy behavior.

    The proposed code is parsed only, not imported, compiled for execution or run.
    The numeric oracle compares two host-authored expressions for 190 int spans.
    """
    if type(proposed) is not bytes or proposed != EXPECTED:
        return {"passed": False, "oracle": ORACLE}
    node = ast.parse(proposed).body[1]
    if ast.dump(node.body[-1].value, include_attributes=False) != ast.dump(
            ast.parse("closed_width(start, end)", mode="eval").body, include_attributes=False):
        return {"passed": False, "oracle": ORACLE}
    agree = all(end - start + 1 == len(range(start, end + 1))
                for start in range(-9, 10) for end in range(start, 10))
    return dict(passed=agree, oracle=ORACLE, valid_spans=190,
                same_point_inclusive=True, guards_preserved_bytewise=True,
                non_target_preserved_bytewise=True, model_code_executed=False)
