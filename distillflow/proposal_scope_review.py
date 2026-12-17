"""Read two explicitly selected local files; report only static scope.

Both original pins come from the caller. Stable local staging is required;
neither the pins nor a passing scope review establish trust in the author,
correctness, safety, permission to apply, or protection from local file races.
"""
import json
import keyword
import os
from pathlib import Path
import re
import sys

from . import personal_rt_coverage_cli as staging
from ._ollama import digest, is_digest, require
from .code_edit import _display_diff, _review_bytes
from .task_result_handoff import _read_stable, _stage


_FLAGS = frozenset(("--source", "--source-sha256", "--proposal", "--proposal-sha256",
                    "--target", "--symbol"))
_SOURCE_LIMIT, _PROPOSAL_LIMIT, _DIFF_LIMIT = 8192, 16384, 16384


def _options(argv):
    require(len(argv) == len(_FLAGS) * 2 and set(argv[::2]) == _FLAGS
            and all(type(s) is str and s and not s.startswith("-") and "\0" not in s
                    for s in argv[1::2]), "OPTIONS")
    picked = dict(zip(argv[::2], argv[1::2]))
    require(is_digest(picked["--source-sha256"]) and is_digest(picked["--proposal-sha256"])
            and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}\.py", picked["--target"])
            and not keyword.iskeyword(picked["--symbol"])
            and len(picked["--symbol"].encode("utf-8")) <= 256
            and picked["--symbol"].isidentifier(), "INPUT")
    # Prevent display / parser discrepancies from invisible identifier controls.
    require(all(c.isprintable() for c in picked["--symbol"]), "SYMBOL")
    return picked


def _inspect_exact(source, proposal, target, symbol):
    require(type(source) is bytes and 0 < len(source) <= _SOURCE_LIMIT
            and type(proposal) is bytes and 0 < len(proposal) <= _PROPOSAL_LIMIT,
            "INPUT_LENGTH")
    # The shared checker parses the exact two-string JSON and compiles syntax
    # only, then constructs changed from the exact original prefix/suffix.
    changed, at, old_end, new_end = _review_bytes(symbol, source, proposal.decode("utf-8"), exact_symbol=True)
    require(len(changed) <= _SOURCE_LIMIT and 0 <= at < old_end <= len(source)
            and at < new_end <= len(changed) and source[:at] == changed[:at]
            and source[old_end:] == changed[new_end:], "EXACT_RANGE")
    diff = _display_diff(source, changed, target)
    require(len(diff.encode("utf-8")) <= _DIFF_LIMIT, "DISPLAY_LIMIT")
    return changed, dict(status="STATIC_SCOPE_MATCH", target=target, symbol=symbol,
                source_sha256=digest(source), proposal_sha256=digest(proposal),
                proposed_sha256=digest(changed), range=dict(start=at, before_end=old_end,
                                                             after_end=new_end),
                diff=diff, execution="NOT_RUN", origin="UNVERIFIED",
                authorized_dispatch=False, release=False, formal_acceptance=False)


def _inspect(source, proposal, target, symbol):
    return _inspect_exact(source, proposal, target, symbol)[1]


def _identity(st):
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_nlink


def _read_pair(picked, root):
    require(root is not None, "INSTALLED_ONLY")
    source, proposal = (_stage(picked[key], Path(root)) for key in ("--source", "--proposal"))
    require(source.suffix.lower() == ".py" and proposal.suffix.lower() == ".json", "TYPE")
    a, b = source.lstat(), proposal.lstat()
    require(a.st_ino and b.st_ino and not os.path.samestat(a, b)
            and 0 < a.st_size <= _SOURCE_LIMIT and 0 < b.st_size <= _PROPOSAL_LIMIT,
            "INPUT_PAIR")
    before = _read_stable(source, _SOURCE_LIMIT, before=a)
    require(digest(before) == picked["--source-sha256"], "SOURCE_PIN")
    reply = _read_stable(proposal, _PROPOSAL_LIMIT, before=b)
    require(digest(reply) == picked["--proposal-sha256"], "PROPOSAL_PIN")
    for path, initial in ((source, a), (proposal, b)):
        staging._path_components(path, directory=False)
        require(_identity(path.lstat()) == _identity(initial), "FILE_CHANGED")
    return (source, proposal), (_identity(a), _identity(b)), before, reply


def _run(argv, root):
    picked = _options(argv)
    paths, identities, before, reply = _read_pair(picked, root)
    result = _inspect(before, reply, picked["--target"], picked["--symbol"])
    _check_pair_identity(paths, identities)
    return result


def _check_pair_identity(paths, identities):
    for path, identity in zip(paths, identities):
        staging._path_components(path, directory=False)
        require(_identity(path.lstat()) == identity, "FILE_CHANGED")


def main(argv=None, *, installed_root=None):
    try:
        row = _run(list(sys.argv[1:] if argv is None else argv), installed_root)
    except (Exception, KeyboardInterrupt):
        print('{"status":"HOLD","execution":"NOT_RUN","authorized_dispatch":false,"release":false}',
              file=sys.stderr)
        return 2
    try:
        # JSON's ASCII representation also escapes all non-ASCII display
        # controls, independent of the Windows console's chosen encoding.
        print(json.dumps(row, allow_nan=False, ensure_ascii=True, sort_keys=True), flush=True)
        return 0
    except (OSError, ValueError, KeyboardInterrupt):
        return 2
