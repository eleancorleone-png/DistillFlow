"""Selected integer comparison: read bounded local data, never load an arm."""
import json
from pathlib import Path
import sys

from . import pure_integer_data as integer
from .selected_task_intent import _read_pinned
from .state import canonical, digest


_ROLES = ("baseline", "candidate", "policy")
_OPTIONS = {name for role in _ROLES for name in ("--" + role, "--" + role + "-sha256")}
_POLICY_SCHEMA = "DF-INTEGER-REVIEW/1"
_RESULT_SCHEMA = "DF-INTEGER-REVIEW-RESULT/1"
_MAX_POLICY = 4096
_MAX_CASES = 16
_MAX_RESULT = 16384
_SAFETY = dict(execution_eligible=False, dispatch=False, release=False,
               formal_acceptance=False)
_HOLD = dict(_SAFETY, status="HOLD", reason="INTEGER_DATA_REVIEW_UNAVAILABLE")


def _arguments(argv):
    if len(argv) != 2 * len(_OPTIONS) or set(argv[::2]) != _OPTIONS:
        raise ValueError("select exactly three files and their independent digests")
    return dict(zip(argv[::2], argv[1::2]))


def _object(pairs):
    row = {}
    for key, value in pairs:
        if key in row:
            raise ValueError("duplicate policy field")
        row[key] = value
    return row


def _decimal(token):
    if len(token.removeprefix("-")) > integer._MAX_DECIMAL:
        raise ValueError("integer token too long")
    return integer._checked(int(token))


def _non_integer(_token):
    raise ValueError("policy numbers must be integers")


def _policy(raw):
    if type(raw) is not bytes or not 1 <= len(raw) <= _MAX_POLICY:
        raise ValueError("policy size")
    document = json.loads(raw.decode("utf-8"), object_pairs_hook=_object,
                          parse_int=_decimal, parse_float=_non_integer,
                          parse_constant=_non_integer)
    if (type(document) is not dict or set(document) != {"schema", "target", "signature", "cases"}
            or document["schema"] != _POLICY_SCHEMA or not integer._name(document["target"])):
        raise ValueError("policy fields")
    names = document["signature"]
    if (type(names) is not list or not 1 <= len(names) <= integer._MAX_ARGS
            or not all(map(integer._name, names)) or len(set(names)) != len(names)):
        raise ValueError("policy signature")
    cases = document["cases"]
    if type(cases) is not list or not 1 <= len(cases) <= _MAX_CASES:
        raise ValueError("policy case count")
    seen = set()
    prepared = []
    for row in cases:
        if type(row) is not dict or set(row) != {"inputs", "expected"} or type(row["inputs"]) is not list:
            raise ValueError("policy case fields")
        inputs = tuple(row["inputs"])
        integer._arguments(inputs, len(names))
        expected = integer._checked(row["expected"])
        if inputs in seen:
            raise ValueError("duplicate input vector")
        seen.add(inputs)
        prepared.append((inputs, expected))
    return document["target"], tuple(names), prepared


def review(arguments, installed_root):
    selected = {role: arguments["--" + role] for role in _ROLES}
    if len({Path(value) for value in selected.values()}) != len(_ROLES):
        raise ValueError("distinct selections required")
    pins = {role: arguments["--" + role + "-sha256"] for role in _ROLES}

    def read(role, limit):
        return _read_pinned(selected[role], pins[role], installed_root, limit)

    target, signature, cases = _policy(read("policy", _MAX_POLICY))
    sides = ("baseline", "candidate")
    expressions = {
        role: integer._prepare(read(role, integer._MAX_SOURCE), target, signature)
        for role in sides
    }
    totals = {role: dict(matched=0, mismatch=0) for role in sides}
    observations = []
    for number, (inputs, expected) in enumerate(cases, 1):
        row = dict(number=number, expected=expected)
        for role in sides:
            actual = integer._evaluate(expressions[role], signature, inputs)
            status = "matched" if actual == expected else "mismatch"
            totals[role][status] += 1
            row[role] = dict(actual=actual, status=status)
        observations.append(row)
    return dict(
        _SAFETY,
        status="CANDIDATE_MISMATCH" if totals["candidate"]["mismatch"] else "CANDIDATE_MATCHED",
        schema=_RESULT_SCHEMA, profile=integer._PROFILE[0],
        profile_sha256=digest(canonical(integer._PROFILE)), policy_sha256=pins["policy"],
        cases=observations,
        baseline=dict(source_sha256=pins["baseline"], totals=totals["baseline"]),
        candidate=dict(source_sha256=pins["candidate"], totals=totals["candidate"]),
    )


def main(argv, *, installed_root):
    try:
        result = review(_arguments(argv), installed_root)
        wire = canonical(result)
        if len(wire) + 1 > _MAX_RESULT:
            raise ValueError("result size")
    except (OSError, ValueError, TypeError, OverflowError, RecursionError, MemoryError, KeyboardInterrupt):
        result = _HOLD
        wire = canonical(result)
    try:
        sys.stdout.buffer.write(wire + b"\n")
        sys.stdout.buffer.flush()
    except (OSError, ValueError):
        return 2
    return {"CANDIDATE_MATCHED": 0, "CANDIDATE_MISMATCH": 3, "HOLD": 2}[result["status"]]
