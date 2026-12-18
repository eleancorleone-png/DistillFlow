"""Personal Windows transaction: one approved edit, one fixed two-pass test.

Private, current, operator-owned local sandbox, SDK and interpreter are trusted.
No deployment to the source tree. Transactions are consumed by exclusive mkdir;
never delete, restore or clone this journal to issue a second execution. Digests
pin exact choices, not the identity of the human making them. Process crashes,
not whole-machine rollback or malicious same-user state replacement, are covered.
"""
from contextlib import contextmanager
import ctypes
import json
import os
from pathlib import Path
import re
import secrets
import stat

from ._ollama import _invalid, _unique, digest, is_digest, require, wire
from .code_edit import _display_diff, _scope
from .file_personal import _engine
from .local_context import _label, _MAX_VERSION
from .patch_test_policy import _freeze, _result, policy_sha256, run_policy
from .pure_integer_data import half_binding, pilot_binding, review_half_role, review_pilot_role

_PROFILE = "DF.W07.PATCH.ISOLATED/1"
_TERMINAL = {"VERIFIED", "RESTORED", "HOLD"}
_HALF_PROFILE = "DF.W07.PUBLIC-HALF.FIXTURE/1"
_PINNED_PASS = "PINNED_DATA_POLICY_PASS"


def _half_fixture():
    # The half case and real policy from the native transaction regression.
    # The installed path cannot accept any other code or policy.
    return dict(profile=_HALF_PROFILE, project_id="public-half-fixture",
                task="Round odd values up.", target="logic.py", symbol="half",
                source_utf8="def half(n):\n    return n // 2\n",
                candidate_utf8="def half(n):\n    return (n + 1) // 2\n",
                policy=dict(symbol="half", timeout_ms=5000,
                            cases=[{"args": [4], "expected": 2}, {"args": [5], "expected": 3}]))


def _half_proposal():
    f = _half_fixture()
    original, candidate = f["source_utf8"].encode(), f["candidate_utf8"].encode()
    return wire(dict(profile=_HALF_PROFILE, status="SYNTHETIC_FIXTURE",
                     decision="FIXED_PUBLIC_FIXTURE", fixture_sha256=digest(wire(f)),
                     target=f["target"], symbol=f["symbol"], source_sha256=digest(original),
                     proposed_sha256=digest(candidate), proposed_utf8=f["candidate_utf8"],
                     diff=_display_diff(original, candidate, f["target"])))


_PILOT_PROFILE = "DF.W11.PUBLIC-TRIPLE-074.FIXTURE/1"
_PILOT_FIXTURE_PIN = "8db3815af192abd0ef13446612e3c9a5c1af63bb80fcb1ce242a8e08aedd9770"


def _pilot_fixture():
    f = json.loads("{\"candidate_utf8\":\"def triple(n):\\n    return n * 3\\n\",\"policy\":{\"cases\":[{\"args\":[-2],\"expected\":-6},{\"args\":[3],\"expected\":9}],\"symbol\":\"triple\",\"timeout_ms\":5000},\"profile\":\"DF.W11.PUBLIC-TRIPLE-074.FIXTURE/1\",\"project_id\":\"public-triple-074-fixture\",\"source_utf8\":\"def triple(n):\\n    return n * 2\\n\",\"symbol\":\"triple\",\"target\":\"logic.py\",\"task\":\"Correct the integer triple result.\"}")
    require(digest(wire(f)) == _PILOT_FIXTURE_PIN, "PILOT_FIXTURE_PIN")
    return f


def _pilot_proposal():
    f = _pilot_fixture()
    a, b = f["source_utf8"].encode(), f["candidate_utf8"].encode()
    return wire(dict(profile=_PILOT_PROFILE, status="SYNTHETIC_FIXTURE",
                     decision="FIXED_PUBLIC_FIXTURE", fixture_sha256=_PILOT_FIXTURE_PIN,
                     target=f["target"], symbol=f["symbol"], source_sha256=digest(a),
                     proposed_sha256=digest(b), proposed_utf8=f["candidate_utf8"],
                     diff=_display_diff(a, b, f["target"])))


def _pilot_identity(source):
    st = source.stat()
    require(type(st.st_dev) is int and type(st.st_ino) is int and st.st_ino > 0,
            "PILOT_SOURCE_IDENTITY")
    return [st.st_dev, st.st_ino]


def _pilot_directory_identity(root):
    path = _local(root, directory=True)
    st = path.lstat()
    require(stat.S_ISDIR(st.st_mode) and not st.st_file_attributes & 0x400
            and type(st.st_dev) is int and type(st.st_ino) is int and st.st_ino > 0,
            "PILOT_ROOT_IDENTITY")
    return [st.st_dev, st.st_ino]


def _local(arg, *, directory=False):
    raw = os.fspath(arg)
    require(type(raw) is str and re.match(r"^[A-Za-z]:[\\/]", raw), "ABSOLUTE_PATH")
    path = _engine().local_path(raw)
    _engine().require_long_path(path)
    if directory:
        st = path.lstat()
        require(stat.S_ISDIR(st.st_mode) and not st.st_file_attributes & 0x400,
                "PRIVATE_DIRECTORY")
    else:
        _engine().check_regular(path)
    return path


def _folder(root, transaction_id):
    require(type(transaction_id) is str and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", transaction_id),
            "TRANSACTION_ID")
    return _local(root, directory=True) / ("tx-" + transaction_id)


def _read(path, maximum=_MAX_VERSION):
    with _engine().held(_local(path)):
        with path.open("rb") as stream:
            data = stream.read(maximum + 1)
            require(len(data) <= maximum, "FILE_LIMIT")
            return data


def _review(body, source, candidate, target, symbol, *, fixture=False):
    require(type(body) is bytes and 0 < len(body) <= 1048576 and type(candidate) is bytes
            and 0 < len(candidate) <= _MAX_VERSION and source != candidate, "PROPOSAL")
    try:
        proposal = json.loads(body.decode(), object_pairs_hook=_unique, parse_constant=_invalid)
        i, j, outside = _scope(source, symbol)
        a, b, changed = _scope(candidate, symbol)
        require(source[:i] == candidate[:a] and source[j:] == candidate[b:] and outside == changed,
                "OUTSIDE_FUNCTION")
        fields = dict(status=("SYNTHETIC_FIXTURE" if fixture else "PROPOSAL_READY"),
                      decision=("FIXED_PUBLIC_FIXTURE" if fixture else "SEMANTIC_REVIEW_REQUIRED"),
                      target=target, symbol=symbol, source_sha256=digest(source),
                      proposed_sha256=digest(candidate), proposed_utf8=candidate.decode(),
                      diff=_display_diff(source, candidate, target))
        require(type(proposal) is dict and all(proposal.get(k) == v for k, v in fields.items()),
                "PROPOSAL_CHANGED")
    except (SyntaxError, OverflowError, RecursionError) as exc:
        raise ValueError("INVALID_PROPOSAL") from exc


def preview(*, root, transaction_id, source_root, source, target, symbol, source_sha256, proposal,
            candidate, policy, scope, fixture=False, pinned_data=False, _pilot=False):
    """Review-only: an exact R36 artifact or the one fixed public fixture."""
    require(type(fixture) is bool, "PROPOSAL_KIND")
    require(type(pinned_data) is bool and (not pinned_data or fixture), "VERIFICATION_MODE")
    require(type(_pilot) is bool and (not _pilot or (fixture and pinned_data)), "PILOT_MODE")
    folder = _folder(root, transaction_id)
    source = _local(source)
    project = _local(source_root, directory=True)
    sandbox = folder.parent.resolve(strict=True)
    physical = project.resolve(strict=True)
    require(source.is_relative_to(project) and source.resolve(strict=True).is_relative_to(physical)
            and not sandbox.is_relative_to(physical) and not physical.is_relative_to(sandbox),
            "SEPARATE_SANDBOX")
    require(type(scope) is str and 0 < len(scope) <= 1024 and scope.strip() and
            _label(target) and type(symbol) is str and symbol.isidentifier(), "EDIT_SCOPE")
    policy_pin = policy_sha256(policy)
    require(policy["symbol"] == symbol and len(policy["cases"]) >= 2, "POLICY_TARGET")
    original = _read(source)
    require(is_digest(source_sha256) and digest(original) == source_sha256, "SOURCE_CHANGED")
    if fixture:
        f = _pilot_fixture() if _pilot else _half_fixture()
        prefix = f["profile"] + ":"
        require(scope.startswith(prefix)
                and is_digest(scope.removeprefix(prefix))
                and target == f["target"] and symbol == f["symbol"]
                and original == f["source_utf8"].encode()
                and candidate == f["candidate_utf8"].encode()
                and wire(policy) == wire(f["policy"])
                and proposal == (_pilot_proposal() if _pilot else _half_proposal()), "FIXTURE_SCOPE")
    _review(proposal, original, candidate, target, symbol, fixture=fixture)
    intent = dict(profile=_PROFILE, root=str(folder.parent), transaction_id=transaction_id,
                  scope=scope, source_root=str(project), source=str(source), target=target, symbol=symbol,
                  source_sha256=source_sha256, proposal_sha256=digest(proposal),
                  candidate_sha256=digest(candidate), policy_sha256=policy_pin,
                  case_count=len(policy["cases"]), release=False)
    if fixture:
        intent["fixture_profile"] = f["profile"]
    if pinned_data:
        intent["pinned_data"] = pilot_binding() if _pilot else half_binding()
    if _pilot:
        require(source == project / "logic.py" and project == sandbox.parent / "source"
                and sandbox.name == "transactions", "PILOT_HOME")
        intent["source_identity"] = _pilot_identity(source)
        intent["root_identity"] = _pilot_directory_identity(sandbox)
        _pilot_cases(intent)
    pin = digest(wire(intent))
    return dict(intent=intent, intent_sha256=pin,
                apply_sha256=digest(wire(["apply-isolated", pin])),
                test_sha256=digest(wire(["test-before-and-after", pin])))


@contextmanager
def _lock(folder, *, fresh=False):
    # Kernel handle released on process death. No stale lock eviction.
    _local(folder, directory=True)
    e = _engine()
    path = folder / "active.lock"
    if not fresh:
        _local(path)
    h = e.create_file(str(path), 0x80000000, 0, None, 1 if fresh else 3, 0x00200000, None)
    if h == e.w.HANDLE(-1).value:
        raise OSError(ctypes.get_last_error(), "LOCK")
    try:
        snapshot = e.snapshot(h)
        e.match_path(path, snapshot[0])
        yield snapshot
    finally:
        require(e.close_file(h), "LOCK_CLOSE")


def _persist(folder, name, data, *, replace=False):
    _local(folder, directory=True)
    temporary = folder / ("new-" + secrets.token_hex(12))
    with temporary.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    # Windows rename is no-replace. Only the private journal is replaceable.
    if replace:
        os.replace(temporary, folder / name)
    else:
        os.rename(temporary, folder / name)


def _save(folder, state, phase, **updates):
    next_state = dict(state, phase=phase, **updates)
    _persist(folder, "state.json", wire([next_state, digest(wire(next_state))]),
             replace="phase" in state)
    state.update(next_state)


def _report(state):
    phase = state["phase"]
    intent = state["intent"]
    return dict(status=phase if phase in _TERMINAL else "IN_PROGRESS", reason=state["reason"],
                transaction_id=intent["transaction_id"], intent_sha256=digest(wire(intent)),
                baseline=state["baseline"], result=state["result"], restored=state["restored"],
                delivery=(str(Path(intent["root"]) / ("tx-" + intent["transaction_id"]) / "work.py")
                          if phase == "VERIFIED" else None), release=False)


def _hold(transaction_id, pin, reason):
    return dict(status="HOLD", reason=reason, transaction_id=transaction_id, intent_sha256=pin,
                baseline=None, result=None, delivery=None, restored=False, release=False)


def _verify(path, expected):
    data = _read(path)
    require(digest(data) == expected, "CONTROLLED_FILE_CHANGED")
    return data


def _move(folder, origin, destination, expected):
    # Do not clobber an operator edit. The original contents remain available
    # under either origin or destination, even across a process crash.
    src, dst = folder / origin, folder / destination
    _verify(src, expected)
    os.rename(src, dst)
    _verify(dst, expected)


def _restore(folder, s, reason, *, uncertain):
    i = s["intent"]
    work, base = folder / "work.py", folder / "before.bin"
    _save(folder, s, "RESTORING", reason=reason, uncertain=uncertain)
    if os.path.lexists(base):
        _verify(base, i["source_sha256"])
        if os.path.lexists(work):
            _move(folder, "work.py", "rejected.bin", i["candidate_sha256"])
        _move(folder, "before.bin", "work.py", i["source_sha256"])
    _verify(work, i["source_sha256"])
    _save(folder, s, "HOLD" if uncertain else "RESTORED", restored=True)
    return _report(s)


def _summary(row, intent, *, baseline):
    count = intent["case_count"]
    require(row["policy_sha256"] == intent["policy_sha256"]
            and row["source_sha256"] == intent["source_sha256" if baseline else "candidate_sha256"]
            and row["case_count"] == count, "TEST_SCOPE")
    if row["status"] not in ("PASS", "FAIL"):
        return False
    results = row["results"]
    require(len(results) == count and all(type(v["passed"]) is bool for v in results)
            and row["passed"] == sum(v["passed"] for v in results)
            and row["failed"] == count - row["passed"]
            and (row["status"] == "PASS") == (row["failed"] == 0), "TEST_COUNTS")
    return (0 < row["failed"] < count) if baseline else row["failed"] == 0


def _half_cases(intent):
    # Compare the pinned intent with this installed fixture, not with claims
    # from either arm. Do not reopen paths from a retained intent.
    f = _half_fixture()
    policy, pin = _freeze(f["policy"])
    fixed = dict(profile=_PROFILE, fixture_profile=f["profile"], target=f["target"],
                 symbol=f["symbol"], source_sha256=digest(f["source_utf8"].encode()),
                 candidate_sha256=digest(f["candidate_utf8"].encode()),
                 proposal_sha256=digest(_half_proposal()), policy_sha256=pin,
                 case_count=len(policy["cases"]), release=False)
    if "pinned_data" in intent:
        fixed["pinned_data"] = half_binding()
    variable = {"transaction_id", "root", "source_root", "source", "scope"}
    prefix = f["profile"] + ":"
    require(type(intent) is dict and intent.keys() == fixed.keys() | variable
            and all(type(intent[k]) is type(v) and intent[k] == v for k, v in fixed.items())
            and all(type(intent[k]) is str and intent[k] for k in variable)
            and intent["scope"].startswith(prefix)
            and is_digest(intent["scope"][len(prefix):]), "FIXTURE_INTENT")
    return policy["cases"]


def _pilot_cases(intent):
    # Compare the pinned intent with this installed fixture, not with claims
    # from either arm. Do not reopen paths from a retained intent.
    f = _pilot_fixture()
    policy, pin = _freeze(f["policy"])
    fixed = dict(profile=_PROFILE, fixture_profile=f["profile"], target=f["target"],
                 symbol=f["symbol"], source_sha256=digest(f["source_utf8"].encode()),
                 candidate_sha256=digest(f["candidate_utf8"].encode()),
                 proposal_sha256=digest(_pilot_proposal()), policy_sha256=pin,
                 case_count=len(policy["cases"]), release=False)
    fixed["pinned_data"] = pilot_binding()
    for key in ("source_identity", "root_identity"):
        identity = intent.get(key)
        require(type(identity) is list and len(identity) == 2
                and all(type(v) is int for v in identity) and identity[1] > 0, "PILOT_IDENTITY")
        fixed[key] = identity
    variable = {"transaction_id", "root", "source_root", "source", "scope"}
    prefix = f["profile"] + ":"
    require(type(intent) is dict and intent.keys() == fixed.keys() | variable
            and all(type(intent[k]) is type(v) and intent[k] == v for k, v in fixed.items())
            and all(type(intent[k]) is str and intent[k] for k in variable)
            and intent["scope"].startswith(prefix)
            and is_digest(intent["scope"][len(prefix):]), "FIXTURE_INTENT")
    return policy["cases"]


def _half_report(row, intent, cases, *, baseline):
    """Shared with prior advice. Check internal consistency, not provenance."""
    fields = {"status", "policy_sha256", "source_sha256", "case_count", "passed", "failed", "results"}
    require(type(row) is dict and row.keys() == fields
            and type(row["status"]) is str and is_digest(row["policy_sha256"])
            and is_digest(row["source_sha256"])
            and type(intent["case_count"]) is int and intent["case_count"] == len(cases) == 2
            and all(type(row[k]) is int for k in ("case_count", "passed", "failed"))
            and type(row["results"]) is list, "FIXTURE_REPORT")
    if row["status"] in ("PASS", "FAIL"):
        require(len(row["results"]) == len(cases), "FIXTURE_CASE_COUNT")
        for item, case in zip(row["results"], cases):
            require(type(item) is dict and item.keys() == {"observed", "passed"}
                    and type(item["observed"]) is int
                    and item["passed"] is _result(item["observed"], case)["passed"],
                    "FIXTURE_OBSERVATION")
    ok = _summary(row, intent, baseline=baseline)
    # Keep the 017 baseline oracle: any other mixed failure is insufficient.
    # Candidate success already requires every ordered policy comparison.
    return ok and (not baseline or tuple(v["observed"] for v in row["results"]) == (2, 2))


def _pinned_observation(row, intent, *, baseline):
    """Validate the ordered evidence without reevaluating retained source."""
    pilot = intent.get("fixture_profile") == _PILOT_PROFILE
    cases = _pilot_cases(intent) if pilot else _half_cases(intent)
    return _pinned_observation_bound(row, cases, intent["pinned_data"],
                                     intent["source_sha256" if baseline else "candidate_sha256"],
                                     baseline=baseline, _pilot=pilot)


def _pinned_observation_bound(row, cases, data, source_sha256, *, baseline, _pilot=False):
    """Validate fixed half observations from already trusted path-free anchors."""
    role = "baseline" if baseline else "candidate"
    checks = dict(mode=data["mode"], role=role, profile_sha256=data["profile_sha256"],
                  fixture_sha256=data[role + "_fixture_sha256"], policy_sha256=data["policy_sha256"],
                  source_sha256=source_sha256,
                  case_count=len(cases))
    require(type(row) is dict and row.keys() == checks.keys() | {"status", "passed", "failed", "results"}
            and all(type(row[k]) is type(v) and row[k] == v for k, v in checks.items())
            and type(row["results"]) is list and len(row["results"]) == len(cases)
            and type(row["passed"]) is int and type(row["failed"]) is int, "PINNED_REPORT")
    values = []
    for p, (item, case) in enumerate(zip(row["results"], cases)):
        require(type(item) is dict
                and item.keys() == {"position", "args", "expected", "observed", "status", "passed"}
                and type(item["position"]) is int and item["position"] == p
                and wire(item["args"]) == wire(case["args"])
                and type(item["expected"]) is int and item["expected"] == case["expected"]
                and type(item["passed"]) is bool, "PINNED_CASE")
        v = item["observed"]
        if item["status"] == "rejected":
            require(v is None and item["passed"] is False, "PINNED_REJECTION")
        else:
            require(type(v) is int and item["passed"] is (v == case["expected"])
                    and item["status"] == ("matched" if item["passed"] else "mismatch"),
                    "PINNED_OBSERVATION")
        values.append(v)
    passed = sum(v["passed"] for v in row["results"])
    status = ("REJECTED" if None in values else "PASS" if passed == len(cases) else "FAIL")
    require(row["status"] == status and row["passed"] == passed
            and row["failed"] == len(cases) - passed, "PINNED_COUNTS")
    return status != "REJECTED" and values == (([-4, 6] if baseline else [-6, 9])
                                                if _pilot else ([2, 2] if baseline else [2, 3]))


def _pinned_run(source, intent, *, baseline):
    role = "baseline" if baseline else "candidate"
    pilot = intent.get("fixture_profile") == _PILOT_PROFILE
    if pilot:
        _pilot_cases(intent)
    binding, observed = (review_pilot_role if pilot else review_half_role)(role, source)
    require(binding == intent["pinned_data"], "PINNED_PROFILE")
    rows = [dict(position=p, args=list(v.inputs), expected=v.expected, observed=v.actual,
                 status=v.status, passed=v.status == "matched") for p, v in enumerate(observed)]
    passed = sum(v["passed"] for v in rows)
    status = ("REJECTED" if any(v["status"] == "rejected" for v in rows)
              else "PASS" if passed == len(rows) else "FAIL")
    return dict(mode=binding["mode"], role=role, profile_sha256=binding["profile_sha256"],
                fixture_sha256=binding[role + "_fixture_sha256"], policy_sha256=binding["policy_sha256"],
                source_sha256=digest(source), status=status, passed=passed, failed=len(rows) - passed,
                case_count=len(rows), results=rows)


def _test_arm(source, policy, intent, *, baseline):
    if intent.get("fixture_profile") == _PILOT_PROFILE:
        _pilot_cases(intent)
        return _pinned_run(source, intent, baseline=baseline)
    if "pinned_data" in intent:
        return _pinned_run(source, intent, baseline=baseline)
    return run_policy(source, policy, expected_policy_sha256=intent["policy_sha256"])


def _verdict(row, intent, *, baseline):
    if "pinned_data" in intent:
        return _pinned_observation(row, intent, baseline=baseline)
    if "fixture_profile" in intent:
        return _half_report(row, intent, _half_cases(intent), baseline=baseline)
    return _summary(row, intent, baseline=baseline)


def _run(folder, state, original, candidate, policy):
    i = state["intent"]
    if i.get("fixture_profile") == _PILOT_PROFILE:
        _pilot_cases(i)  # Before any staging, including if its pinned_data key is missing.
    work = folder / "work.py"
    _save(folder, state, "STAGING")
    _persist(folder, "work.py", original)
    _save(folder, state, "BASELINE")
    before = _test_arm(_verify(work, i["source_sha256"]), policy, i, baseline=True)
    state["baseline"] = before
    if not _verdict(before, i, baseline=True):
        return _restore(folder, state, "BASELINE_" + before["status"], uncertain=True)
    _save(folder, state, "APPLYING")
    _move(folder, "work.py", "before.bin", i["source_sha256"])
    _persist(folder, "work.py", candidate)
    _save(folder, state, "TESTING")
    after = _test_arm(_verify(work, i["candidate_sha256"]), policy, i, baseline=False)
    state["result"] = after
    if not _verdict(after, i, baseline=False):
        definitive = ("FAIL",) if "fixture_profile" in i else ("FAIL", "REJECTED")
        return _restore(folder, state, "TEST_" + after["status"],
                        uncertain=after["status"] not in definitive)
    if "fixture_profile" in i:
        require(_verdict(before, i, baseline=True), "FIXTURE_BASELINE_CHANGED")
    _verify(work, i["candidate_sha256"])
    _verify(folder / "before.bin", i["source_sha256"])
    _save(folder, state, "VERIFIED", reason=_PINNED_PASS if "pinned_data" in i else "FIXED_POLICY_PASS")
    return _report(state)


def execute(*, approve_apply, approve_test, _fresh_only=False, **inputs):
    """Consume both explicit approvals once. Existing transactions are read-only."""
    plan = preview(**inputs)
    i, pin = plan["intent"], plan["intent_sha256"]
    require(is_digest(approve_apply) and approve_apply == plan["apply_sha256"]
            and is_digest(approve_test) and approve_test == plan["test_sha256"], "APPROVAL")
    source = Path(i["source"])
    folder = _folder(i["root"], i["transaction_id"])
    try:
        # Deny writes and deletes for the entire transaction, including baseline.
        with _engine().held(source):
            if i.get("fixture_profile") == _PILOT_PROFILE:
                require(_fresh_only is True and _pilot_identity(source) == i["source_identity"]
                        and _pilot_directory_identity(folder.parent) == i["root_identity"],
                        "PILOT_SCOPE_DRIFT")
            original = _verify(source, i["source_sha256"])
            try:
                folder.mkdir()
            except FileExistsError:
                if _fresh_only:
                    return _hold(i["transaction_id"], pin, "NEW_TRANSACTION_REQUIRED")
                return status(root=i["root"], transaction_id=i["transaction_id"], intent_sha256=pin)
            with _lock(folder, fresh=True):
                if i.get("fixture_profile") == _PILOT_PROFILE:
                    require(_pilot_directory_identity(folder.parent) == i["root_identity"],
                            "PILOT_ROOT_DRIFT")
                state = dict(intent=i, baseline=None, result=None, restored=False, reason=None)
                try:
                    return _run(folder, state, original, inputs["candidate"], inputs["policy"])
                except (Exception, KeyboardInterrupt) as exc:
                    if "phase" not in state or state["phase"] in _TERMINAL:
                        raise
                    return _restore(folder, state, "INTERRUPTED_" + type(exc).__name__,
                                    uncertain=True)
    except (Exception, KeyboardInterrupt):
        return _hold(i["transaction_id"], pin, "CHECK_STATE_AND_RECOVER")


def _inspect(root, transaction_id, pin, *, recover, fixture_only, _pilot=False):
    require(is_digest(pin) and type(fixture_only) is bool, "INTENT_SHA256")
    try:
        folder = _folder(root, transaction_id)
        observed_root = _pilot_directory_identity(folder.parent) if _pilot else None
        with _lock(folder):
            s, checksum = json.loads(_read(folder / "state.json", 524288).decode(),
                                     object_pairs_hook=_unique, parse_constant=_invalid)
            i = s["intent"]
            require(digest(wire(s)) == checksum and digest(wire(i)) == pin and
                    i["profile"] == _PROFILE and i["transaction_id"] == transaction_id
                    and i["root"] == str(folder.parent), "STATE_DRIFT")
            require(type(_pilot) is bool and
                    _pilot is (i.get("fixture_profile") == _PILOT_PROFILE), "PILOT_SCOPE")
            profile = _PILOT_PROFILE if _pilot else _HALF_PROFILE
            require(not fixture_only or i.get("fixture_profile") == profile, "FIXTURE_SCOPE")
            require("pinned_data" not in i or i.get("fixture_profile") == profile, "VERIFICATION_MODE")
            if "fixture_profile" in i:
                (_pilot_cases if _pilot else _half_cases)(i)
                if _pilot:
                    require(observed_root == i["root_identity"]
                            == _pilot_directory_identity(folder.parent), "PILOT_ROOT_DRIFT")
                if "pinned_data" in i:
                    for field, baseline in (("baseline", True), ("result", False)):
                        if s[field] is not None:
                            _pinned_observation(s[field], i, baseline=baseline)
                if s["phase"] == "VERIFIED":
                    require(s.keys() == {"intent", "phase", "reason", "baseline", "result", "restored"}
                            and s["reason"] == (_PINNED_PASS if "pinned_data" in i else "FIXED_POLICY_PASS")
                            and s["restored"] is False,
                            "FIXTURE_TERMINAL")
            if s["phase"] == "VERIFIED":
                _verify(folder / "work.py", i["candidate_sha256"])
                _verify(folder / "before.bin", i["source_sha256"])
                require(_verdict(s["baseline"], i, baseline=True)
                        and _verdict(s["result"], i, baseline=False), "VERDICT")
            elif s["phase"] in ("RESTORED", "HOLD"):
                require(s["restored"] is True, "RESTORATION")
                _verify(folder / "work.py", i["source_sha256"])
            elif s["phase"] in ("STAGING", "BASELINE", "APPLYING", "TESTING", "RESTORING"):
                if _pilot:
                    # No pilot resume route may change an uncertain copy.
                    return _hold(transaction_id, pin, "PILOT_INTERRUPTION_NO_REPLAY")
                if recover:
                    if s["phase"] == "RESTORING":
                        return _restore(folder, s, s["reason"], uncertain=s["uncertain"])
                    return _restore(folder, s, "INTERRUPTED_" + s["phase"], uncertain=True)
            else:
                raise ValueError("STATE")
            if _pilot:
                require(_pilot_directory_identity(folder.parent) == i["root_identity"],
                        "PILOT_ROOT_DRIFT")
            return _report(s)
    except (Exception, KeyboardInterrupt):
        return _hold(transaction_id, pin, "BUSY_MISSING_OR_CONFLICT")


def recover(*, root, transaction_id, intent_sha256, fixture_only=False):
    """Never run tests, apply again, or resend. Unknown results remain HOLD."""
    return _inspect(root, transaction_id, intent_sha256, recover=True, fixture_only=fixture_only)


def status(*, root, transaction_id, intent_sha256, fixture_only=False):
    return _inspect(root, transaction_id, intent_sha256, recover=False, fixture_only=fixture_only)


_RESUME_FILES = frozenset(("active.lock", "state.json", "work.py", "before.bin"))
_RESUME_KEYS = {"intent", "phase", "reason", "baseline", "result", "restored"}


def _resume_dir(path):
    require(_local(path, directory=True) == path, "RECOVERY_DIRECTORY")
    info = path.lstat()
    require(info.st_dev and info.st_ino, "RECOVERY_DIRECTORY_IDENTITY")
    return (info.st_dev, info.st_ino, info.st_ctime_ns, info.st_mtime_ns)


def _resume_read(path, maximum):
    # Reuse the established no-write/no-delete shared handle; compare its
    # complete snapshot before and after the bounded read, including identity.
    e = _engine()
    with e.held(_local(path)) as (handle, before):
        with path.open("rb") as stream:
            body = stream.read(maximum + 1)
        require(len(body) <= maximum and e.snapshot(handle) == before,
                "RECOVERY_FILE_CHANGED")
    return body, before


def _resume_folder(root, transaction_id, installed_root):
    folder = _folder(root, transaction_id)
    home, transactions = folder.parent.parent, folder.parent
    install = Path(installed_root).resolve(strict=True)
    require(str(transactions) == os.fspath(root)
            and re.fullmatch(r"[0-9a-f]{32}", transaction_id)
            and re.fullmatch(r"df24-[0-9a-f]{16}", home.name)
            and transactions.name == "transactions"
            and not home.is_relative_to(install) and not install.is_relative_to(home),
            "RECOVERY_WORKSPACE")
    return folder


def _resume_snapshot(folder, txid, pin, lock_snapshot):
    """Called only under the existing exclusive transaction handle."""
    require(is_digest(pin), "RECOVERY_INTENT")
    home = folder.parent.parent
    source_dir = home / "source"
    dirs = (home, folder.parent, folder, source_dir)
    identities = tuple(_resume_dir(path) for path in dirs)
    require({p.name for p in folder.iterdir()} == _RESUME_FILES, "RECOVERY_CONFLICT")
    journal, journal_id = _resume_read(folder / "state.json", 524288)
    s, checksum = json.loads(journal.decode(), object_pairs_hook=_unique,
                             parse_constant=_invalid)
    require(type(s) is dict and s.keys() == _RESUME_KEYS and s["phase"] == "APPLYING"
            and s["restored"] is False and s["reason"] is None and s["result"] is None
            and is_digest(checksum) and digest(wire(s)) == checksum
            and journal == wire([s, checksum]), "RECOVERY_STATE")
    i = s["intent"]
    _half_cases(i)
    require(i.get("pinned_data") == half_binding()
            and digest(wire(i)) == pin and i["transaction_id"] == txid
            and i["root"] == str(folder.parent) and i["source_root"] == str(source_dir)
            and i["source"] == str(source_dir / "logic.py"),
            "RECOVERY_MODE")
    require(_verdict(s["baseline"], i, baseline=True), "RECOVERY_BASELINE")
    sample = _half_fixture()
    original, original_id = _resume_read(folder / "before.bin", 128)
    candidate, candidate_id = _resume_read(folder / "work.py", 128)
    require(original == sample["source_utf8"].encode("ascii")
            and candidate == sample["candidate_utf8"].encode("ascii"),
            "RECOVERY_ISOLATED_BYTES")
    require(len({item[0] for item in (lock_snapshot, journal_id, original_id, candidate_id)}) == 4
            and tuple(_resume_dir(path) for path in dirs) == identities
            and {p.name for p in folder.iterdir()} == _RESUME_FILES,
            "RECOVERY_IDENTITY")
    fingerprint = digest(wire([digest(journal), identities, lock_snapshot, journal_id,
                               original_id, candidate_id, digest(original), digest(candidate)]))
    return s, fingerprint
