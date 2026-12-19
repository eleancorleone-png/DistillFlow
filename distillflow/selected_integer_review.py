"""Selected integer comparison: read bounded local data, never load an arm."""
import hmac
import json
import os
from pathlib import Path
import sys

from . import pure_integer_data as integer
from . import selected_task_intent
from .selected_task_intent import _HEX, _read_pinned, _read_stable, _selected_path
from .state import canonical, digest


_ROLES = ("baseline", "candidate", "policy")
_PROPOSAL_ROLES = ("baseline", "proposal", "policy")

def _options(roles):
    return {name for role in roles for name in ("--" + role, "--" + role + "-sha256")}


_OPTIONS = _options(_ROLES)
_PROPOSAL_OPTIONS = _options(_PROPOSAL_ROLES)
_POLICY_SCHEMA = "DF-INTEGER-REVIEW/1"
_RESULT_SCHEMA = "DF-INTEGER-REVIEW-RESULT/1"
_PROPOSAL_RESULT_SCHEMA = "DF-INTEGER-PROPOSAL-REVIEW-RESULT/1"
_MAX_POLICY = 4096
_MAX_PROPOSAL = 4096
_MAX_CASES = 16
_MAX_RESULT = 16384
_SAFETY = dict(execution_eligible=False, dispatch=False, release=False,
               formal_acceptance=False)
_HOLD = dict(_SAFETY, status="HOLD", reason="INTEGER_DATA_REVIEW_UNAVAILABLE")


def _arguments(argv):
    if len(argv) != 2 * len(_OPTIONS) or set(argv[::2]) not in (_OPTIONS, _PROPOSAL_OPTIONS):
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


def _proposal(raw):
    if type(raw) is not bytes or not 1 <= len(raw) <= _MAX_PROPOSAL:
        raise ValueError("proposal size")
    doc = json.loads(raw.decode("utf-8"), object_pairs_hook=_object,
                     parse_float=_non_integer, parse_constant=_non_integer)
    if type(doc) is not dict or set(doc) != {"before", "after"}:
        raise ValueError("proposal fields")
    tokens = []
    for key in ("before", "after"):
        value = doc[key]
        if (type(value) is not str or not value.strip() or len(value) > integer._MAX_SOURCE
                or not all(32 <= ord(ch) <= 126 for ch in value)):
            raise ValueError("proposal must be single-line printable ASCII")
        tokens.append(value.encode("ascii"))
    if tokens[0] == tokens[1]:
        raise ValueError("unchanged proposal")
    return tuple(tokens)


def _expression_span(source, expr):
    # AST columns index UTF-8 bytes. The unchanged 042 grammar is ASCII.
    # Count original line endings so a CRLF never changes a byte coordinate.
    crlfs = source.count(b"\r\n")
    if source.count(b"\r") != crlfs or (crlfs and crlfs != source.count(b"\n")):
        raise ValueError("unsupported line endings")
    lines = source.split(b"\n")
    starts = [0]
    for line in lines[:-1]:
        starts.append(starts[-1] + len(line) + 1)

    def offset(line, column):
        if (type(line) is not int or type(column) is not int
                or not 1 <= line <= len(lines) or not 0 <= column <= len(lines[line - 1].rstrip(b"\r"))):
            raise ValueError("expression coordinates")
        return starts[line - 1] + column

    start = offset(expr.lineno, expr.col_offset)
    end = offset(expr.end_lineno, expr.end_col_offset)
    if not 0 <= start < end <= len(source):
        raise ValueError("expression coordinates")
    return start, end


def _pinned_proposal_inputs(arguments, installed_root, *, select=None):
    if select is None:
        select = _selected_path
    limits = {"baseline": integer._MAX_SOURCE, "proposal": _MAX_PROPOSAL, "policy": _MAX_POLICY}
    files = {}
    for role in _PROPOSAL_ROLES:
        expected = arguments["--" + role + "-sha256"]
        if type(expected) is not str or not _HEX.fullmatch(expected):
            raise ValueError("explicit SHA-256 required")
        path = select(arguments["--" + role], installed_root)
        stat = path.lstat()
        if any(path == other or os.path.samestat(stat, identity)
               for other, identity, _ in files.values()):
            raise ValueError("distinct file identities required")
        files[role] = path, stat, expected
    selected = {}
    for role, (path, stat, expected) in files.items():
        raw = _read_stable(path, limits[role], before=stat)
        if not hmac.compare_digest(digest(raw), expected):
            raise ValueError("selected bytes did not match")
        selected[role] = raw
    return selected


def _review_proposal(arguments, installed_root):
    return _evaluate_proposal(_pinned_proposal_inputs(arguments, installed_root))


def _evaluate_proposal(files):
    target, signature, cases = _policy(files["policy"])
    baseline = files["baseline"]
    before, after = _proposal(files["proposal"])
    checked_baseline = integer._prepare(baseline, target, signature)
    first, last = _expression_span(baseline, checked_baseline)
    start = baseline.find(before)
    if start < first or start + len(before) > last or baseline.find(before, start + 1) >= 0:
        raise ValueError("replacement missing, repeated, or outside expression")
    old_end = start + len(before)
    new_end = start + len(after)
    candidate = baseline[:start] + after + baseline[old_end:]
    checked_candidate = integer._prepare(candidate, target, signature)
    first, last = _expression_span(candidate, checked_candidate)
    if not first <= start < new_end <= last:
        raise ValueError("replacement outside candidate expression")
    result = _comparison(
        {"baseline": checked_baseline, "candidate": checked_candidate},
        signature, cases, {role: digest(raw) for role, raw in
                           (("baseline", baseline), ("candidate", candidate), ("policy", files["policy"]))},
    )
    return dict(result, schema=_PROPOSAL_RESULT_SCHEMA,
                proposal=dict(source_sha256=digest(files["proposal"]),
                              baseline_range=[start, old_end], candidate_range=[start, new_end]))


def review(arguments, installed_root):
    if "--proposal" in arguments:
        return _review_proposal(arguments, installed_root)
    selected = {role: arguments["--" + role] for role in _ROLES}
    if len({Path(value) for value in selected.values()}) != len(_ROLES):
        raise ValueError("distinct selections required")
    pins = {role: arguments["--" + role + "-sha256"] for role in _ROLES}

    def read(role, limit):
        return _read_pinned(selected[role], pins[role], installed_root, limit)

    target, signature, cases = _policy(read("policy", _MAX_POLICY))
    expressions = {
        role: integer._prepare(read(role, integer._MAX_SOURCE), target, signature)
        for role in ("baseline", "candidate")
    }
    return _comparison(expressions, signature, cases, pins)


def _comparison(expressions, signature, cases, pins):
    sides = ("baseline", "candidate")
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


_BINDING_PREVIEW = "--binding-preview"
_BOUND_EVALUATE = "--bound-evaluate"
_BINDING_MODES = (_BINDING_PREVIEW, _BOUND_EVALUATE)
_BINDING_DOMAIN = "DF-TASK-BOUND-INTEGER-REVIEW/1"
_BOUND_HOLD = dict(_SAFETY, status="HOLD", reason="TASK_BOUND_INTEGER_REVIEW_UNAVAILABLE")


def _bound_review(argv, installed_root):
    mode, *tokens = argv
    task_options = {"--task-file", "--task-sha256"}
    draft_options = {"--draft-capsule", "--draft-capsule-sha256"}
    options = {"--" + role + "-sha256" for role in _PROPOSAL_ROLES}
    if mode == _BOUND_EVALUATE:
        options |= _PROPOSAL_OPTIONS | {"--expected-binding-sha256"}
    selected_options = set(tokens[::2])
    if (len(tokens) != 2 * (len(options) + len(task_options))
            or selected_options not in (options | task_options, options | draft_options)):
        raise ValueError("invalid task binding arguments")
    args = dict(zip(tokens[::2], tokens[1::2]))
    if "--draft-capsule" in args:
        _, _, prepared = selected_task_intent._read_draft(
            args["--draft-capsule"], args["--draft-capsule-sha256"], installed_root)
    else:
        prepared = selected_task_intent.prepare(args["--task-file"], args["--task-sha256"], installed_root)
    if len(canonical(prepared)) + 1 > selected_task_intent._MAX_PACKET:
        raise ValueError("task packet limit")
    if prepared["status"] != "UNSENT":
        return prepared

    pins = [(role, args["--" + role + "-sha256"]) for role in _PROPOSAL_ROLES]
    if any(not _HEX.fullmatch(pin) for _, pin in pins):
        raise ValueError("explicit SHA-256 required for every role")
    binding = dict(domain=_BINDING_DOMAIN, task_source_sha256=prepared["selected_sha256"],
                   task_request_sha256=prepared["instruction_request"]["sha256"],
                   verification_roles=pins)
    binding_sha256 = digest(canonical(binding))
    if mode == _BINDING_PREVIEW:
        return dict(_SAFETY, status="BINDING_PREVIEW", binding=binding, binding_sha256=binding_sha256)

    retained = args["--expected-binding-sha256"]
    if not _HEX.fullmatch(retained) or not hmac.compare_digest(retained, binding_sha256):
        raise ValueError("retained task binding did not match")
    # The three path values remain opaque until both the original W06 request
    # and the complete domain-separated, ordered role binding have matched.
    result = _review_proposal(args, installed_root)
    return dict(result, binding=binding, binding_sha256=binding_sha256)


def _validate_proposal_verdict(record, *, bound=False):
    """Validate the existing 061/078 verdict without evaluation or rendering."""
    def need(ok):
        if not ok:
            raise ValueError("invalid integer proposal verdict")

    def fields(value, keys):
        need(type(value) is dict and set(value) == set(keys.split()))

    def number(value):
        need(type(value) is int and abs(value) <= integer._MAX_VALUE)
        return value

    def pin(value):
        need(type(value) is str and _HEX.fullmatch(value))

    fields(record, "schema status profile profile_sha256 policy_sha256 baseline candidate "
                   "proposal cases execution_eligible dispatch release formal_acceptance"
                   + (" binding binding_sha256" if bound else ""))
    need(record["schema"] == _PROPOSAL_RESULT_SCHEMA and
         record["profile"] == integer._PROFILE[0] and
         all(record[k] is False for k in ("execution_eligible", "dispatch", "release", "formal_acceptance")))
    pin(record["profile_sha256"])
    pin(record["policy_sha256"])
    rows = record["cases"]
    need(type(rows) is list and 1 <= len(rows) <= _MAX_CASES)
    sides = ("baseline", "candidate")
    observed_totals = {side: {"matched": 0, "mismatch": 0} for side in sides}
    for index, row in enumerate(rows, 1):
        fields(row, "number expected baseline candidate")
        need(number(row["number"]) == index)
        expected = number(row["expected"])
        for side in sides:
            observed = row[side]
            fields(observed, "status actual")
            state = "matched" if expected == number(observed["actual"]) else "mismatch"
            need(observed["status"] == state)
            observed_totals[side][state] += 1
    for side in sides:
        info = record[side]
        fields(info, "source_sha256 totals")
        pin(info["source_sha256"])
        totals = info["totals"]
        fields(totals, "matched mismatch")
        for key, count in totals.items():
            need(number(count) == observed_totals[side][key])
    status = "CANDIDATE_MISMATCH" if observed_totals["candidate"]["mismatch"] else "CANDIDATE_MATCHED"
    need(record["status"] == status)
    proposal = record["proposal"]
    fields(proposal, "source_sha256 baseline_range candidate_range")
    pin(proposal["source_sha256"])
    starts = []
    for side in sides:
        span = proposal[side + "_range"]
        need(type(span) is list and len(span) == 2)
        lo, hi = map(number, span)
        need(0 <= lo < hi <= integer._MAX_SOURCE)
        starts.append(lo)
    need(starts[0] == starts[1])
    if bound:
        binding = record["binding"]
        fields(binding, "domain task_source_sha256 task_request_sha256 verification_roles")
        need(binding["domain"] == _BINDING_DOMAIN)
        pin(binding["task_source_sha256"])
        pin(binding["task_request_sha256"])
        ordered = [("baseline", record["baseline"]["source_sha256"]),
                   ("proposal", proposal["source_sha256"]), ("policy", record["policy_sha256"])]
        # Producer memory contains tuples; an exact JSON round trip contains lists.
        roles = binding["verification_roles"]
        need(type(roles) is list and len(roles) == len(ordered))
        for pair, expected in zip(roles, ordered):
            need(type(pair) in (list, tuple) and tuple(pair) == expected)
        pin(record["binding_sha256"])
        need(record["binding_sha256"] == digest(canonical(binding)))
    return status


def _validate_bound_verdict_bytes(raw):
    """Verify exact retained 078 bytes without consulting paths, roles or state."""
    record = json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=_object,
                        parse_int=_decimal, parse_float=_non_integer,
                        parse_constant=_non_integer)
    if canonical(record) + b"\n" != raw:
        raise ValueError("not canonical 078 verdict bytes")
    status = _validate_proposal_verdict(record, bound=True)
    if record["profile_sha256"] != digest(canonical(integer._PROFILE)):
        raise ValueError("not the retained proposal profile")
    return record, status


def main_readback(argv, *, installed_root):
    """Read exact retained 078 bytes; their history, source and scope stay unverified."""
    try:
        if len(argv) != 4 or set(argv[::2]) != {"--file", "--expected-sha256"}:
            raise ValueError("select one retained verdict and its independent SHA-256")
        args = dict(zip(argv[::2], argv[1::2]))
        raw = _read_pinned(args["--file"], args["--expected-sha256"], installed_root, _MAX_RESULT)
        _, status = _validate_bound_verdict_bytes(raw)
    except (OSError, ValueError, TypeError, OverflowError, RecursionError, MemoryError, KeyboardInterrupt):
        print("TASK_BOUND_VERDICT_READBACK_UNAVAILABLE", file=sys.stderr)
        return 2
    try:
        sys.stdout.buffer.write(raw)
        sys.stdout.buffer.flush()
    except (OSError, ValueError):
        return 2
    return 0 if status == "CANDIDATE_MATCHED" else 3


def main(argv, *, installed_root):
    bound = bool(argv and argv[0] in _BINDING_MODES)
    try:
        result = _bound_review(argv, installed_root) if bound else review(_arguments(argv), installed_root)
        wire = canonical(result)
        if len(wire) + 1 > _MAX_RESULT:
            raise ValueError("result size")
    except (OSError, ValueError, TypeError, OverflowError, RecursionError, MemoryError, KeyboardInterrupt):
        result = _BOUND_HOLD if bound else _HOLD
        wire = canonical(result)
    try:
        sys.stdout.buffer.write(wire + b"\n")
        sys.stdout.buffer.flush()
    except (OSError, ValueError):
        return 2
    return {"CANDIDATE_MATCHED": 0, "CANDIDATE_MISMATCH": 3, "HOLD": 2,
            "BINDING_PREVIEW": 0, "CLARIFY": 2}[result["status"]]
