"""Read-only pure-data evaluation bound to one current private offline draft."""

from hmac import compare_digest
import os
from pathlib import Path
import sys

from .one_local_reviewed_revision import (
    _BASE, _EXTENDED, _LIMIT, _REVISION, _decode_current_revision, _eligible_revision, _opened,
)
from .personal_draft_workspace import _SCOPE, _document, _need, _plain_file, _project_id
from .selected_integer_review import (
    _MAX_RESULT, _PROPOSAL_ROLES, _SAFETY, _evaluate_proposal, _pinned_proposal_inputs,
)
from .selected_task_intent import _HEX
from .state import canonical, digest

_HOLD = "CURRENT_OFFLINE_DRAFT_VERIFY_HOLD"
_BINDING = "DF-LOCAL-OFFLINE-DRAFT-DATA-BINDING/1"
_RESULT = "DF-LOCAL-OFFLINE-DRAFT-DATA-RESULT/1"
_PREVIEW = "--binding-preview"
_VERIFY = "--bound-evaluate"


def _arguments(argv):
    _need(os.name == "nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
    mode, *tokens = argv
    options = {"--directory", "--project-id"} | {"--" + role + "-sha256" for role in _PROPOSAL_ROLES}
    if mode == _VERIFY:
        options |= {"--expected-binding-sha256"} | {"--" + role for role in _PROPOSAL_ROLES}
    _need(mode in (_PREVIEW, _VERIFY) and len(tokens) == 2 * len(options) and set(tokens[::2]) == options)
    return mode, dict(zip(tokens[::2], tokens[1::2]))


def _current_snapshot(root, seal, project_id, entries):
    project, original_pin, original, baseline = _opened(root, seal, project_id)
    current, active, revision_pin = "ORIGINAL", original, None
    if entries == _EXTENDED:
        row = _document(root / _REVISION, _LIMIT)
        active = _decode_current_revision(row, project, original_pin, baseline)
        current, revision_pin = "REVISION", digest(canonical(row))
    packet = active["draft"]
    return dict(project=project, original_envelope_sha256=original_pin,
                revision_envelope_sha256=revision_pin, current=current,
                draft_sha256=active["draft_sha256"], task_source_sha256=packet["selected_sha256"],
                task_request_sha256=packet["instruction_request"]["sha256"])


def _evaluate(argv, installed_root, guard):
    mode, args = _arguments(argv)
    project_id, directory = _project_id(args["--project-id"]), args["--directory"]
    roles = [(role, args["--" + role + "-sha256"]) for role in _PROPOSAL_ROLES]
    _need(all(_HEX.fullmatch(pin) for _, pin in roles))
    root = Path(directory)
    with guard(directory, installed_root, personal_draft=True,
               expected_entry_sets=(_BASE, _EXTENDED)) as (seal, entries):
        first = _current_snapshot(root, seal, project_id, entries)
        digestible = dict(domain=_BINDING, workspace=first, verification_roles=roles)
        binding_sha256 = digest(canonical(digestible))
        scope = dict(_SAFETY, origin="UNVERIFIED", scope=_SCOPE, project_id=project_id,
                     current=first["current"], binding_sha256=binding_sha256)
        if mode == _PREVIEW:
            output = dict(scope, schema=_BINDING, status="LOCAL_BINDING_PREVIEW")
            code = 0
        else:
            retained = args["--expected-binding-sha256"]
            _need(_HEX.fullmatch(retained) and compare_digest(retained, binding_sha256))

            def select(value, installed):
                chosen = _eligible_revision(value, installed, directory)
                _need(_plain_file(chosen.lstat()))
                return chosen

            inputs = _pinned_proposal_inputs(args, installed_root, select=select)
            result = _evaluate_proposal(inputs)
            _need(result["status"] in ("CANDIDATE_MATCHED", "CANDIDATE_MISMATCH"))
            # Do not return the older evidence or binding shape, even nested.
            projection = dict(cases=result["cases"], baseline_totals=result["baseline"]["totals"],
                              candidate_totals=result["candidate"]["totals"])
            output = dict(scope, schema=_RESULT, status="LOCAL_" + result["status"],
                          comparison=projection)
            code = 0 if result["status"] == "CANDIDATE_MATCHED" else 3
        wire = canonical(output) + b"\n"
        _need(len(wire) <= _MAX_RESULT)
        with guard(directory, installed_root, expected_entries=entries, personal_draft=True) as observed:
            _need(observed == seal and _current_snapshot(root, seal, project_id, entries) == first)
        # Return while the original native root handle is still held; the
        # command emits one bounded record after the final consistency check.
        _need(sys.stdout.buffer.write(wire) == len(wire))
        sys.stdout.buffer.flush()
        return code


def main(argv, *, installed_root, guard):
    try:
        return _evaluate(argv, installed_root, guard)
    except (Exception, KeyboardInterrupt):
        print(_HOLD, file=sys.stderr)
        return 2
