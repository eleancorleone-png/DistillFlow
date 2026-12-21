"""Read-only pure-data evaluation bound to one current private offline draft."""

from hmac import compare_digest
import os
from pathlib import Path
import sys

from .one_local_reviewed_revision import (
    _BASE, _EXTENDED, _LIMIT, _REVISION, _decode_current_revision, _eligible_revision, _identity, _opened,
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
_RETAINED_ORIGINAL_LEAF = ".df-personal-offline-verify-result.json"
_REVISED_RESULT_LEAF = ".df-personal-offline-revision-1-verify-result.json"


def _isolated_windows_entry():
    return os.name == "nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode


def _arguments(argv, *, bind_current_for_keep=False):
    _need(_isolated_windows_entry())
    mode, *tokens = argv
    options = {"--directory", "--project-id"} | {"--" + role + "-sha256" for role in _PROPOSAL_ROLES}
    if mode == _VERIFY:
        options |= {"--" + role for role in _PROPOSAL_ROLES}
        if not bind_current_for_keep:
            options.add("--expected-binding-sha256")
    _need(mode in (_PREVIEW, _VERIFY) and len(tokens) == 2 * len(options) and set(tokens[::2]) == options)
    return mode, dict(zip(tokens[::2], tokens[1::2]))


def _read_current(root, seal, project_id, entries):
    project, original_pin, original, baseline = _opened(root, seal, project_id)
    current, active, revision_pin = "ORIGINAL", original, None
    if entries == _EXTENDED:
        row = _document(root / _REVISION, _LIMIT)
        active = _decode_current_revision(row, project, original_pin, baseline)
        current, revision_pin = "REVISION", digest(canonical(row))
    packet = active["draft"]
    snapshot = dict(project=project, original_envelope_sha256=original_pin,
                    revision_envelope_sha256=revision_pin, current=current,
                    draft_sha256=active["draft_sha256"], task_source_sha256=packet["selected_sha256"],
                    task_request_sha256=packet["instruction_request"]["sha256"])
    return snapshot, original["draft"], active["draft"]


def _current_snapshot(root, seal, project_id, entries):
    return _read_current(root, seal, project_id, entries)[0]


def _binding_sha256(snapshot, roles):
    return digest(canonical(dict(domain=_BINDING, workspace=snapshot, verification_roles=roles)))


def _evaluate(argv, installed_root, guard, *, keep=None, keep_reserved=None, bind_current_for_keep=False,
              observe_reviewed_original=None):
    # Internal opt-in only for the existing local retention callback; never a
    # standalone evaluator option or a user-supplied expected pin substitute.
    _need(not bind_current_for_keep or (callable(keep) and keep_reserved is not None))
    revision_keep = observe_reviewed_original is not None
    _need(not revision_keep or (bind_current_for_keep and keep_reserved == _REVISED_RESULT_LEAF
                                and callable(observe_reviewed_original)))
    mode, args = _arguments(argv, bind_current_for_keep=bind_current_for_keep)
    _need(keep is None or mode == _VERIFY)
    project_id, directory = _project_id(args["--project-id"]), args["--directory"]
    roles = [(role, args["--" + role + "-sha256"]) for role in _PROPOSAL_ROLES]
    _need(all(_HEX.fullmatch(pin) for _, pin in roles))
    root = Path(directory)
    admitted = (_EXTENDED | {_RETAINED_ORIGINAL_LEAF}) if revision_keep else None
    scope_args = dict(expected_entries=admitted) if revision_keep else dict(expected_entry_sets=(_BASE, _EXTENDED))
    with guard(directory, installed_root, personal_draft=True, **scope_args) as guarded:
        seal, entries = (guarded, admitted) if revision_keep else guarded
        lineage = _EXTENDED if revision_keep else entries
        first = _current_snapshot(root, seal, project_id, lineage)
        original_evidence = observe_reviewed_original(root, seal, project_id, first) if revision_keep else None
        binding_sha256 = _binding_sha256(first, roles)
        scope = dict(_SAFETY, origin="UNVERIFIED", scope=_SCOPE, project_id=project_id,
                     current=first["current"], binding_sha256=binding_sha256)
        if mode == _PREVIEW:
            output = dict(scope, schema=_BINDING, status="LOCAL_BINDING_PREVIEW")
            code = 0
        else:
            if not bind_current_for_keep:
                retained = args["--expected-binding-sha256"]
                _need(_HEX.fullmatch(retained) and compare_digest(retained, binding_sha256))

            observed_inputs = []

            def select(value, installed):
                chosen = _eligible_revision(value, installed, directory)
                _need(_plain_file(chosen.lstat()))
                reserved = ((keep_reserved, _RETAINED_ORIGINAL_LEAF) if revision_keep else
                            (() if keep_reserved is None else (keep_reserved,)))
                for leaf in reserved:
                    _need(chosen.name.casefold() != leaf)
                    for ancestor in chosen.parents:
                        try:
                            (ancestor / leaf).lstat()
                        except FileNotFoundError:
                            continue
                        _need(False)
                if keep is not None:
                    observed_inputs.append((chosen, _identity(chosen)))
                return chosen

            inputs = _pinned_proposal_inputs(args, installed_root, select=select)
            selection = tuple(observed_inputs)

            def recheck_inputs():
                observed_inputs.clear()
                fresh = _pinned_proposal_inputs(args, installed_root, select=select)
                _need(tuple(observed_inputs) == selection and fresh == inputs)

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
            _need(observed == seal and _current_snapshot(root, seal, project_id, lineage) == first)
            if revision_keep:
                _need(observe_reviewed_original(root, seal, project_id, first) == original_evidence)
        if revision_keep:
            return keep(root, first, entries, roles, wire, code, recheck_inputs, original_evidence)
        if keep is not None:
            return keep(root, first, entries, roles, wire, code, recheck_inputs)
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
