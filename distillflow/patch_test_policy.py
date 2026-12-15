"""Bounded CPython integer-function test policy. NOT a general Python sandbox.

The SDK caller must separately authorize patch and tests. Trusted: the local
operator, installed CPython/stdlib and SDK, host and private temp directory.
The test input is *data*, never a command or module path. Only a single pure
integer function can pass the worker gate. No imported project code. No access
from the accepted expression language to ambient capabilities. General project
test suites require a different, OS-isolated runner and a separate approval.
"""
import hashlib
import json
import keyword
import os
import re
import subprocess
import sys
import tempfile


def _integer(n):
    return type(n) is int and abs(n) <= 10**9


def _message(s):
    return type(s) is str and len(s) <= 128 and s.isascii() and s.isprintable()


def _freeze(policy):
    """Validate and detach every mutable container; hash exactly what runs."""
    if type(policy) is not dict or policy.keys() != {"symbol", "cases", "timeout_ms"}:
        raise ValueError("POLICY_FIELDS")
    name, cases, timeout = policy["symbol"], policy["cases"], policy["timeout_ms"]
    if (type(name) is not str or not re.fullmatch(r"[A-Za-z_]\w{0,63}", name, re.ASCII)
            or keyword.iskeyword(name) or name in ("int", "ValueError", "__builtins__")
            or type(timeout) is not int or not 1 <= timeout <= 30000
            or type(cases) is not list or not 1 <= len(cases) <= 64):
        raise ValueError("POLICY_LIMIT")
    clean = []
    for case in cases.copy():
        if type(case) is not dict or type(case.get("args")) is not list:
            raise ValueError("POLICY_CASE")
        args = case["args"].copy()
        if not 1 <= len(args) <= 8 or not all(map(_integer, args)):
            raise ValueError("POLICY_ARGUMENTS")
        if clean and len(args) != len(clean[0]["args"]):
            raise ValueError("POLICY_ARITY")
        if case.keys() == {"args", "expected"} and _integer(case["expected"]):
            clean.append({"args": args, "expected": case["expected"]})
        elif (case.keys() == {"args", "raises", "message"}
              and type(case["raises"]) is str and case["raises"] == "ValueError"
              and _message(case["message"])):
            clean.append({"args": args, "raises": "ValueError", "message": case["message"]})
        else:
            raise ValueError("POLICY_EXPECTATION")
    if not 1 <= len(clean) <= 64 or not any("expected" in case for case in clean):
        raise ValueError("POLICY_NO_NORMAL_RESULT")
    fixed = {"symbol": name, "cases": clean, "timeout_ms": timeout}
    data = json.dumps(fixed, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return fixed, hashlib.sha256(b"DF.W07.PATCH.INTEGER-TEST/1\x00" + data.encode("ascii")).hexdigest()


def policy_sha256(policy):
    """Digest of the versioned test contract, symbol, ordered cases and timeout."""
    return _freeze(policy)[1]


# Fixed program only. Parse in the child so the timeout covers parsing too.
# Keep the grammar positive: no assignments, attributes, calls (except literal
# ValueError), loops, comprehensions, defaults, or unbounded numeric operators.
# Each expression tree has at most 96 nodes, no shared subexpressions or mutable
# state; each leaf is <= 10^9. Even products stay below 3,000 bits.
_WORKER = r"""
import ast
import json
import sys

def check(ok):
    if not ok:
        raise ValueError()

def annotation(n):
    return n is None or type(n) is ast.Name and n.id == 'int'

def prepare(text, name, arity):
    tree = ast.parse(text, '<controlled>')
    check(len(tree.body) == 1 and type(tree.body[0]) is ast.FunctionDef)
    check(sum(1 for _ in ast.walk(tree)) <= 96)
    fn = tree.body[0]
    sig = fn.args
    check(fn.name == name and not fn.decorator_list and not getattr(fn, 'type_params', ()))
    check(not (sig.vararg or sig.kwarg or sig.kwonlyargs or sig.posonlyargs or sig.defaults))
    check(len(sig.args) == arity and annotation(fn.returns))
    names = {a.arg for a in sig.args}
    check(len(names) == arity and all(annotation(a.annotation) for a in sig.args))
    check(not names.intersection(('ValueError', 'int', '__builtins__')))

    def number(n):
        if type(n) is ast.Name:
            check(n.id in names)
        elif type(n) is ast.Constant:
            check(type(n.value) is int and abs(n.value) <= 10**9)
        elif type(n) is ast.UnaryOp:
            check(type(n.op) in (ast.UAdd, ast.USub))
            number(n.operand)
        elif type(n) is ast.BinOp:
            check(type(n.op) in (ast.Add, ast.Sub, ast.Mult, ast.FloorDiv, ast.Mod))
            number(n.left)
            number(n.right)
        elif type(n) is ast.IfExp:
            condition(n.test)
            number(n.body)
            number(n.orelse)
        else:
            raise ValueError()

    def condition(n):
        if type(n) is ast.BoolOp and type(n.op) in (ast.And, ast.Or):
            for child in n.values:
                condition(child)
        else:
            check(type(n) is ast.Compare)
            check(all(type(op) in (ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE)
                      for op in n.ops))
            number(n.left)
            for child in n.comparators:
                number(child)

    def terminal(n):
        if type(n) is ast.Return:
            number(n.value)
        else:
            check(type(n) is ast.Raise and n.cause is None)
            c = n.exc
            check(type(c) is ast.Call and type(c.func) is ast.Name and c.func.id == 'ValueError')
            check(not c.keywords and len(c.args) == 1 and type(c.args[0]) is ast.Constant)
            s = c.args[0].value
            check(type(s) is str and len(s) <= 128 and s.isascii() and s.isprintable())

    for n in fn.body[:-1]:
        check(type(n) is ast.If and not n.orelse and len(n.body) == 1)
        condition(n.test)
        terminal(n.body[0])
    check(type(fn.body[-1]) is ast.Return)
    number(fn.body[-1].value)
    namespace = {'__builtins__': {}, 'ValueError': ValueError, 'int': int}
    exec(compile(tree, '<controlled>', 'exec', dont_inherit=True), namespace)
    return namespace[name]

source, symbol, inputs = json.load(sys.stdin)
try:
    target = prepare(source, symbol, len(inputs[0]))
except (ValueError, SyntaxError, TypeError, OverflowError, RecursionError):
    print('null')
else:
    observations = []
    for args in inputs:
        try:
            observations.append(target(*args))
        except ValueError as exc:
            observations.append({'raises':'ValueError', 'message':str(exc)})
        except ZeroDivisionError:
            observations.append({'raises':'ZeroDivisionError'})
    print(json.dumps(observations, ensure_ascii=True, separators=(',', ':')))
"""


def _result(observed, case):
    if type(observed) is int and observed.bit_length() <= 3000:
        passed = observed == case.get("expected")
    elif (type(observed) is dict and observed.keys() == {"raises", "message"}
          and observed["raises"] == "ValueError" and _message(observed["message"])):
        passed = "raises" in case and case["message"] == observed["message"]
    elif observed == {"raises": "ZeroDivisionError"}:
        passed = False
    else:
        raise ValueError("INVALID_OBSERVATION")
    return {"observed": observed, "passed": passed}


def run_policy(source, policy, *, expected_policy_sha256):
    """One bounded run. Missing/partial observations are never a test verdict."""
    report = dict(status="REJECTED", policy_sha256=None, source_sha256=None,
                  case_count=0, passed=0, failed=0, results=[])
    try:
        fixed, digest = _freeze(policy)
        report.update(policy_sha256=digest, case_count=len(fixed["cases"]))
        if (type(expected_policy_sha256) is not str or digest != expected_policy_sha256
                or type(source) is not bytes or not 0 < len(source) <= 8192):
            return report
        report["source_sha256"] = hashlib.sha256(source).hexdigest()
        text = source.decode("utf-8")
        if any(re.search(r"^[ \t\f]*#.*?coding[:=]", line) for line in text.split("\n", 2)[:2]):
            return report
        data = json.dumps([text, fixed["symbol"], [c["args"] for c in fixed["cases"]]],
                          ensure_ascii=True).encode("ascii")
    except (ValueError, TypeError, KeyError):
        return report

    if (sys.implementation.name != "cpython" or not sys.executable
            or not os.path.isabs(sys.executable) or getattr(sys, "frozen", False)):
        return dict(report, status="ENVIRONMENT_ERROR")
    try:
        env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR") if k in os.environ}
        with tempfile.TemporaryDirectory(prefix="df-test-") as work:
            child = subprocess.run(
                [sys.executable, "-I", "-B", "-S", "-c", _WORKER], input=data,
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, cwd=work, env=env,
                timeout=fixed["timeout_ms"] / 1000, close_fds=True, shell=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        return dict(report, status="TIMEOUT")
    except KeyboardInterrupt:
        return dict(report, status="INTERRUPTED")
    except (OSError, subprocess.SubprocessError, ValueError):
        return dict(report, status="ENVIRONMENT_ERROR")

    if child.returncode:
        stopped = child.returncode < 0 or child.returncode == 0xC000013A
        return dict(report, status="INTERRUPTED" if stopped else "UNKNOWN")
    try:
        observed = json.loads(child.stdout)
        if observed is None:
            return report
        if type(observed) is not list or len(observed) != report["case_count"]:
            return dict(report, status="UNKNOWN")
        results = [_result(v, c) for v, c in zip(observed, fixed["cases"])]
    except (ValueError, RecursionError):
        return dict(report, status="UNKNOWN")
    passed = sum(row["passed"] for row in results)
    failed = len(results) - passed
    return dict(report, status="FAIL" if failed else "PASS", results=results,
                passed=passed, failed=failed)
