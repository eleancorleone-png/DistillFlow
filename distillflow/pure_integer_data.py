"""Internal AST-as-data reviewer for fixed, public synthetic fixtures.

The checked-in registry is the trust root, not a caller-supplied approval or a
claim about arbitrary Python. This module does not instantiate state or run code.
"""

import ast
from dataclasses import dataclass
import io
import re
import tokenize
from types import MappingProxyType

from .state import canonical, digest


_MAX_SOURCE = 1024
_MAX_ARGS = 4
_MAX_NAME = 32
_MAX_DECIMAL = 20
_MAX_BITS = 64
_MAX_VALUE = (1 << _MAX_BITS) - 1
_MAX_NODES = 64
_MAX_DEPTH = 16
_MAX_OPS = 16
_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z_0-9]*", re.ASCII)
_DECIMAL = re.compile(r"[0-9]+", re.ASCII)
_UNARY = (ast.UAdd, ast.USub)
_BINARY = (ast.Add, ast.Sub, ast.Mult, ast.FloorDiv)
_PROFILE = (
    "distillflow/pure-integer-data/1",
    "ascii/no-comments; module/function/return; exact-int; decimal",
    "positional-name; unary +/-; binary +,-,*,// (floor; zero rejected)",
    (_MAX_SOURCE, _MAX_ARGS, _MAX_NAME, _MAX_DECIMAL, _MAX_BITS,
     _MAX_NODES, _MAX_DEPTH, _MAX_OPS),
)
_PIN_DOMAIN = b"distillflow/pure-integer-data/fixture/1\x00"


class FixtureRejected(ValueError):
    """Fixture or case cannot be evaluated within the fixed profile."""


@dataclass(frozen=True)
class Observation:
    inputs: tuple
    expected: int
    actual: int | None
    status: str
    reason: str | None = None


@dataclass(frozen=True)
class _Fixture:
    source: bytes
    target: str
    signature: tuple
    cases: tuple
    source_pin: str
    fixture_pin: str


# Pins are literal review inputs; never derive them from the runtime registry.
_FIXTURES = MappingProxyType({
    "scale": _Fixture(
        b"def scale(x):\n    return x * 3 - 2\n",
        "scale", ("x",), (((4,), 10), ((5,), 12)),
        "f50e4a5493db1ce439c5a0a323972f6d6a0abb3b212a169864c7d7fdbdf0aba2",
        "f2b8d65cadb354dde6a0934c4d3f09f3772a0cd20790dc5497ec789ea1b9ebb1",
    ),
    "floor_shift": _Fixture(
        b"def floor_shift(x, y):\n    return -(+x) // y\n",
        "floor_shift", ("x", "y"), (((7, 3), -3), ((8, 3), -2), ((1, 0), 0)),
        "d5150fb696fd8e84e351d5a985d063a626741f925bdf643f8843e607005db667",
        "6804c18c8fe1516d422d99ff2146720d675da60e444348706211197f1d04896f",
    ),
    # Exactly one reviewed original/candidate pair from the installed half flow.
    "half-original": _Fixture(
        b"def half(n):\n    return n // 2\n",
        "half", ("n",), (((4,), 2), ((5,), 3)),
        "247b1b9b6d41200b8d422d793f53d8b58650ffc82169ea7a0c31be11675d6730",
        "a81e5cde863647f7da34ba24111b385c0d30e7022026762948dbd2c199aec3b3",
    ),
    "half-candidate": _Fixture(
        b"def half(n):\n    return (n + 1) // 2\n",
        "half", ("n",), (((4,), 2), ((5,), 3)),
        "e42e659b717f574bf83cfce9f0dd2cdc77168c1765c44e65caadaccc945cb8d1",
        "cb32f60af3c4eac314a99b2598207a622566d8db50e5f20c2bff73ad4f5a9d4c",
    ),
})

HALF_MODE = "PINNED_INTEGER_DATA"
_HALF_PROFILE_PIN = "514d5942c76329fa63c5dbdb140beb34f08e6a2c28e13aef183ae4b0f28c7b60"
_HALF_POLICY_PIN = "125a6efca77a9ac2a31923381c16f9519602929abddeb3f495815fa13bcc2da8"
_HALF_CASES = (((4,), 2), ((5,), 3))
_HALF_ROLES = MappingProxyType({"baseline": "half-original", "candidate": "half-candidate"})


def _require(condition, reason):
    if not condition:
        raise FixtureRejected(reason)


def _checked(value):
    _require(type(value) is int, "integer_type")
    _require(value.bit_length() <= _MAX_BITS, "integer_range")
    return value


def _name(value):
    return (type(value) is str and 1 <= len(value) <= _MAX_NAME
            and _IDENTIFIER.fullmatch(value) is not None)


def _source_text(source):
    _require(type(source) is bytes and 1 <= len(source) <= _MAX_SOURCE, "source_limit")
    _require(source.isascii() and b"\x00" not in source, "source_encoding")
    return source.decode("ascii")


def _arguments(inputs, arity):
    _require(type(inputs) is tuple and len(inputs) <= _MAX_ARGS, "input_container")
    _require(len(inputs) == arity, "input_arity")
    for value in inputs:
        _checked(value)


def _verify_pins(fixture_id, fixture):
    _source_text(fixture.source)
    _require(_name(fixture.target), "signature")
    signature = fixture.signature
    _require(type(signature) is tuple and len(signature) <= _MAX_ARGS
             and all(map(_name, signature))
             and len(set(signature)) == len(signature), "signature")
    _require(type(fixture.cases) is tuple and bool(fixture.cases), "case_policy")
    for case in fixture.cases:
        _require(type(case) is tuple and len(case) == 2, "case_policy")
        inputs, expected = case
        _arguments(inputs, len(signature))
        _checked(expected)
    _require(digest(fixture.source) == fixture.source_pin, "source_pin")
    manifest = (fixture_id, _PROFILE, fixture.source_pin, fixture.target,
                signature, fixture.cases)
    _require(digest(_PIN_DOMAIN + canonical(manifest)) == fixture.fixture_pin, "fixture_pin")


def _lex(text):
    # ASCII has already been enforced. String tokens are not in this grammar;
    # rejecting them also prevents implicit concatenation or escaped literals.
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        if token.type == tokenize.NUMBER:
            _require(len(token.string) <= _MAX_DECIMAL
                     and _DECIMAL.fullmatch(token.string) is not None, "decimal_literal")
        elif token.type in (tokenize.COMMENT, tokenize.STRING, tokenize.ERRORTOKEN):
            raise FixtureRejected("token")


def _check_tree(tree):
    pending = [(tree, 1)]
    nodes = 0
    while pending:
        node, depth = pending.pop()
        nodes += 1
        _require(nodes <= _MAX_NODES, "node_budget")
        _require(depth <= _MAX_DEPTH, "depth_budget")
        pending.extend((child, depth + 1) for child in ast.iter_child_nodes(node))


def _check_expression(expr, signature):
    pending = [expr]
    operations = 0
    while pending:
        node = pending.pop()
        kind = type(node)
        if kind is ast.Constant:
            _checked(node.value)
        elif kind is ast.Name:
            _require(type(node.ctx) is ast.Load and node.id in signature, "expression")
        elif kind is ast.UnaryOp and type(node.op) in _UNARY:
            operations += 1
            pending.append(node.operand)
        elif kind is ast.BinOp and type(node.op) in _BINARY:
            operations += 1
            pending.extend((node.right, node.left))
        else:
            raise FixtureRejected("expression")
        _require(operations <= _MAX_OPS, "operation_budget")


def _prepare(source, target, signature):
    text = _source_text(source)
    try:
        _lex(text)
        tree = ast.parse(text)
    except (SyntaxError, tokenize.TokenError, RecursionError, OverflowError, MemoryError) as exc:
        raise FixtureRejected("parse") from exc
    _check_tree(tree)
    _require(type(tree) is ast.Module and not tree.type_ignores
             and len(tree.body) == 1 and type(tree.body[0]) is ast.FunctionDef, "module")
    fn = tree.body[0]
    try:
        type_params = fn.type_params  # Python 3.12+; no dynamic name resolution.
    except AttributeError:
        type_params = ()
    _require(fn.name == target and not fn.decorator_list and fn.returns is None
             and not fn.type_comment and not type_params, "function")
    args = fn.args
    _require(type(args) is ast.arguments and not (args.posonlyargs or args.vararg
             or args.kwonlyargs or args.kw_defaults or args.kwarg or args.defaults), "signature")
    _require(all(type(arg) is ast.arg and arg.annotation is None and not arg.type_comment
                 for arg in args.args)
             and tuple(arg.arg for arg in args.args) == signature, "signature")
    _require(len(fn.body) == 1 and type(fn.body[0]) is ast.Return
             and fn.body[0].value is not None, "body")
    expression = fn.body[0].value
    _check_expression(expression, signature)
    return expression


def _add(left, right):
    if right > 0:
        _require(left <= _MAX_VALUE - right, "integer_range")
    elif right < 0:
        _require(left >= -_MAX_VALUE - right, "integer_range")
    return left + right


def _binary(op, left, right):
    if op is ast.Add:
        return _add(left, right)
    if op is ast.Sub:
        return _add(left, -right)
    if op is ast.Mult:
        if right and left:
            _require(abs(left) <= _MAX_VALUE // abs(right), "integer_range")
        return left * right
    if op is ast.FloorDiv:
        _require(right != 0, "division_by_zero")
        return left // right
    raise FixtureRejected("expression")


def _evaluate(expression, signature, inputs):
    _arguments(inputs, len(signature))
    bindings = dict(zip(signature, inputs))
    budget = _MAX_OPS

    def visit(node):
        nonlocal budget
        kind = type(node)
        if kind is ast.Constant:
            return _checked(node.value)
        if kind is ast.Name:
            return _checked(bindings[node.id])
        _require(budget > 0, "operation_budget")
        budget -= 1
        if kind is ast.UnaryOp:
            operand = _checked(visit(node.operand))
            return _checked(operand if type(node.op) is ast.UAdd else -operand)
        if kind is ast.BinOp:
            left, right = _checked(visit(node.left)), _checked(visit(node.right))
            return _checked(_binary(type(node.op), left, right))
        raise FixtureRejected("expression")

    return _checked(visit(expression))


def _observations(source, fixture):
    expression = _prepare(source, fixture.target, fixture.signature)
    observations = []
    for inputs, expected in fixture.cases:
        try:
            actual = _evaluate(expression, fixture.signature, inputs)
        except FixtureRejected as exc:
            observations.append(Observation(inputs, expected, None, "rejected", str(exc)))
        else:
            status = "matched" if actual == expected else "mismatch"
            observations.append(Observation(inputs, expected, actual, status))
    return tuple(observations)


def review_fixture(fixture_id):
    """Original fixed fixture interface; new half roles require byte binding."""
    _require(type(fixture_id) is str and fixture_id in ("scale", "floor_shift"), "unknown_fixture")
    fixture = _FIXTURES[fixture_id]
    _verify_pins(fixture_id, fixture)
    return _observations(fixture.source, fixture)


def half_binding():
    """Return fixed metadata; never evaluate here (status/recovery are read-only)."""
    baseline = _FIXTURES[_HALF_ROLES["baseline"]]
    candidate = _FIXTURES[_HALF_ROLES["candidate"]]
    _verify_pins(_HALF_ROLES["baseline"], baseline)
    _verify_pins(_HALF_ROLES["candidate"], candidate)
    profile_pin = digest(canonical(_PROFILE))
    _require(profile_pin == _HALF_PROFILE_PIN and baseline.target == candidate.target == "half"
             and baseline.signature == candidate.signature == ("n",)
             and baseline.cases == candidate.cases == _HALF_CASES, "half_profile")
    policy = (HALF_MODE, profile_pin, "half", ("n",), _HALF_CASES,
              baseline.fixture_pin, candidate.fixture_pin)
    _require(digest(canonical(policy)) == _HALF_POLICY_PIN, "half_policy")
    return dict(mode=HALF_MODE, profile_sha256=_HALF_PROFILE_PIN, policy_sha256=_HALF_POLICY_PIN,
                baseline_fixture_sha256=baseline.fixture_pin,
                candidate_fixture_sha256=candidate.fixture_pin)


def review_half_role(role, source):
    """Evaluate only the exact bytes read under the existing transaction lock."""
    _require(type(role) is str and role in _HALF_ROLES, "half_role")
    binding = half_binding()
    fixture = _FIXTURES[_HALF_ROLES[role]]
    _require(type(source) is bytes and source == fixture.source
             and digest(source) == fixture.source_pin, "half_source")
    return binding, _observations(source, fixture)


# No registry or caller-chosen selector: only the two literal pilot roles.
_PILOT_CASES = (((-2,), -6), ((3,), 9))
_PILOT_ROLES = MappingProxyType({
    "baseline": ("triple-074-original", _Fixture(
        b"def triple(n):\n    return n * 2\n", "triple", ("n",), _PILOT_CASES,
        "3a035f1d9cdfa69675d04465bf1a62c523101140eb0be6560b540bb06f945740",
        "e61874dd6493ae86cba6e8d345755d4982dc9faaa055b24def00b7bd0a86b2cd")),
    "candidate": ("triple-074-candidate", _Fixture(
        b"def triple(n):\n    return n * 3\n", "triple", ("n",), _PILOT_CASES,
        "02059db45f36bd3bacc6a1f345b96439ca66b4d7efe2435b8ae64b6030d154ad",
        "cbc28ee569e42bf44719f2c3e9b5f7188296788b24262b3d3e30fbdfa20b2795")),
})
PILOT_MODE = "PINNED_TRIPLE_DATA_074"


def pilot_binding():
    for key, sample in _PILOT_ROLES.values():
        _verify_pins(key, sample)
        _require((sample.target, sample.signature, sample.cases) ==
                 ("triple", ("n",), _PILOT_CASES), "pilot_profile")
    profile = digest(canonical(_PROFILE))
    before, after = (_PILOT_ROLES[role][1].fixture_pin for role in ("baseline", "candidate"))
    pin = "053045524c966fc41b5e1acd085468cd94214098465bfde122643b29cb6cdf20"
    _require(profile == _HALF_PROFILE_PIN and digest(canonical(
        (PILOT_MODE, profile, "triple", ("n",), _PILOT_CASES, before, after))) == pin,
        "pilot_policy")
    return dict(mode=PILOT_MODE, profile_sha256=profile, policy_sha256=pin,
                baseline_fixture_sha256=before, candidate_fixture_sha256=after)


def review_pilot_role(role, source):
    _require(type(role) is str and role in _PILOT_ROLES, "pilot_role")
    binding = pilot_binding()
    _, sample = _PILOT_ROLES[role]
    _require(type(source) is bytes and source == sample.source
             and digest(source) == sample.source_pin, "pilot_source")
    return binding, _observations(source, sample)
