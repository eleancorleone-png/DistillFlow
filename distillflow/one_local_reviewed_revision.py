"""One explicitly confirmed reviewed revision in a personal offline workspace."""

from base64 import b64decode, b64encode
from hmac import compare_digest
import os
from pathlib import Path
import re
from secrets import token_hex
import sys
from time import monotonic

from .handoff_review_cli import _read_line
from .local_draft_revision_review import _revision_path, compare_captured
from .personal_draft_workspace import (
    _DRAFT, _DRAFT_SCHEMA, _MAX_ENVELOPE, _MAX_PROJECT, _PROJECT, _PROJECT_SCHEMA,
    _SCOPE, _WriteUnknown, _decode_envelope, _document, _need, _plain_file,
    _project_id, _publish,
)
from .selected_task_intent import _MAX_DRAFT, _MAX_INPUT, _MAX_PACKET, _draft_capsule, _load_draft, _read_pinned
from .state import canonical, digest

_REVISION = ".df-personal-offline-revision-1.json"
_REVISION_SCHEMA = "DF-PERSONAL-OFFLINE-REVISION-1/1"
_BASE = frozenset({_PROJECT, _DRAFT})
_EXTENDED = _BASE | {_REVISION}
_LIMIT = _MAX_ENVELOPE + 512
_HEX = re.compile(r"[a-f0-9]{64}")
_HOLD = "LOCAL_DRAFT_REVISION_HOLD"
_UNKNOWN = "LOCAL_DRAFT_REVISION_WRITE_UNKNOWN"


def _opened(root, root_binding, project_id):
    project = {"schema": _PROJECT_SCHEMA, "project_id": project_id,
               "root_binding": root_binding}
    _need(_document(root / _PROJECT, _MAX_PROJECT) == project)
    original_row = _document(root / _DRAFT, _MAX_ENVELOPE)
    original = _decode_envelope(original_row,{**project, "schema": _DRAFT_SCHEMA})
    baseline = _load_draft(b64decode(original["draft_capsule_b64"],validate=True))
    _need(baseline[2] == original["draft"])
    return project, digest(canonical(original_row)), original, baseline


def _review_details(baseline, updated, pin):
    report, packet, code = compare_captured(*baseline, updated, pin)
    digestible = canonical(report) + b"\n"
    _need(code == 0 and report["status"] == "LOCAL_DRAFT_INTENT_REVIEW"
          and report["comparison"]["source_bytes_changed"]
          and report["comparison"]["projected_content_changed"]
          and packet["status"] == "UNSENT" and packet["representation"] == "structured"
          and len(digestible) <= _MAX_PACKET)
    return digest(digestible), packet, report


def _review(baseline, updated, pin):
    review_pin, packet, _ = _review_details(baseline, updated, pin)
    return review_pin, packet


def _lineage(project, original_pin, revised_pin, review_pin):
    return {**project,"schema":_REVISION_SCHEMA,"original_envelope_sha256":original_pin,
            "revised_source_sha256":revised_pin,"review_sha256":review_pin}


def _current_revision(path, project, original_pin, baseline):
    return _decode_current_revision(_document(path, _LIMIT), project, original_pin, baseline)


def _decode_current_revision(row, project, original_pin, baseline):
    revised_pin,review_pin = (row.get("revised_source_sha256"),row.get("review_sha256"))
    _need(all(type(pin) is str and _HEX.fullmatch(pin) for pin in (revised_pin, review_pin)))
    revised = _decode_envelope(row,_lineage(project,original_pin,revised_pin,review_pin))
    exact_wire = b64decode(revised["draft_capsule_b64"],validate=True)
    revised_source, observed_pin, packet = _load_draft(exact_wire)
    _need(observed_pin == revised_pin and packet == revised["draft"])
    derived_review, derived_packet = _review(baseline,revised_source,revised_pin)
    _need(compare_digest(derived_review,review_pin) and derived_packet == packet)
    return revised


def _eligible_revision(value, installed_root, workspace):
    candidate = _revision_path(value,installed_root,workspace)
    _need(candidate.name.casefold() != _REVISION)
    for ancestor in candidate.parents:
        try:
            (ancestor / _REVISION).lstat()
        except FileNotFoundError:
            continue
        raise ValueError(_HOLD)
    return candidate


def _identity(path):
    facts = path.lstat()
    _need(_plain_file(facts))
    return (facts.st_dev,facts.st_ino,facts.st_size,facts.st_mtime_ns,facts.st_ctime_ns)


def _emit(row):
    sys.stdout.buffer.write(canonical(row)+b"\n")
    sys.stdout.buffer.flush()


def _confirm(project, original_pin, revised_pin, review_pin, *, original_result_context=None):
    if original_result_context is None:
        domain = ["DF-PERSONAL-OFFLINE-REVISION-CONFIRM/1",project,original_pin,revised_pin,review_pin]
    else:
        domain = ["DF-PERSONAL-RETAINED-ORIGINAL-REVISION-CONFIRM/1",project,original_pin,
                  revised_pin,review_pin,original_result_context]
    challenge = "CONFIRM REVISION " + digest(canonical(domain + [token_hex(32)]))
    stop = monotonic() + 60
    _emit({"status":"CONFIRM_LOCAL_DRAFT_REVISION","project_id":project["project_id"],
           "scope":_SCOPE,"revised_source_sha256":revised_pin,"review_sha256":review_pin,
           "challenge":challenge,"timeout_seconds":60})
    reply = _read_line(stop-monotonic())
    _need(type(reply) is bytes and compare_digest(reply,challenge.encode("ascii"))
          and monotonic() < stop)
    return stop


def _isolated_windows_entry():
    return os.name == "nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode


def operate(argv, installed_root, *, guard, retained_original=None):
    _need(_isolated_windows_entry()
          and len(argv) >= 5 and argv[1:4:2] == ["--directory","--project-id"])
    action, raw, project_id = argv[0], argv[2], _project_id(argv[4])
    path = Path(raw)
    scope = {"project_id":project_id,"scope":_SCOPE}
    if action == "open":
        _need(retained_original is None)
        _need(argv[5:] in ([],["--original"]))
        with guard(raw,installed_root,personal_draft=True,expected_entry_sets=(_BASE,_EXTENDED)) as (seal,entries):
            project,original_pin,original,baseline = _opened(path,seal,project_id)
            if entries == _EXTENDED:
                revised = _current_revision(path/_REVISION,project,original_pin,baseline)
                current = "REVISION"
            else:
                revised,current = None,"ORIGINAL"
            selected = "ORIGINAL" if revised is None or argv[5:] else "REVISION"
            with guard(raw,installed_root,expected_entries=entries,personal_draft=True) as observed:
                _need(observed == seal)
            return {"status":"LOCAL_DRAFT_V2_OPENED","current":current,"selected":selected,
                    **scope,**(revised if selected == "REVISION" else original)}

    reviewing = action == "review-retained-original"
    _need((reviewing and retained_original is not None and len(argv) == 9
           and argv[5::2] == ["--revised-source","--revised-source-sha256"]) or
          (action == "retain" and len(argv) == 11 and argv[5::2] ==
           ["--revised-source","--revised-source-sha256","--review-sha256"]))
    source, revised_pin = argv[6:9:2]
    review_pin = None if reviewing else argv[10]
    _need(all(type(x) is str and _HEX.fullmatch(x) for x in
              ((revised_pin,) if reviewing else (revised_pin, review_pin))))
    layout = _BASE
    if retained_original is not None:
        preserved_leaf, old_binding, verify_retained = retained_original
        _need(preserved_leaf == ".df-personal-offline-verify-result.json"
              and _HEX.fullmatch(old_binding) and callable(verify_retained))
        layout |= {preserved_leaf}
    with guard(raw,installed_root,expected_entries=layout,personal_draft=True) as seal:
        project,original_pin,_,baseline = _opened(path,seal,project_id)
        kept = None if retained_original is None else verify_retained(path,seal,project_id,old_binding)
        selected = _eligible_revision(source,installed_root,raw)
        before = _identity(selected)
        revised = _read_pinned(str(selected),revised_pin,installed_root,_MAX_INPUT)
        _need(_identity(selected) == before)
        if reviewing:
            actual_review, _, report = _review_details(baseline,revised,revised_pin)
            with guard(raw,installed_root,expected_entries=layout,personal_draft=True) as observed:
                _need(observed == seal and _opened(path,observed,project_id)[1] == original_pin
                      and _eligible_revision(source,installed_root,raw) == selected
                      and _identity(selected) == before
                      and verify_retained(path,observed,project_id,old_binding) == kept)
            return dict(status="LOCAL_REVISION_AFTER_RETAINED_ORIGINAL_REVIEW", review_sha256=actual_review,
                        review=report)
        actual_review,packet = _review(baseline,revised,revised_pin)
        _need(compare_digest(actual_review,review_pin))

        # Keep the exact native structured 058 Windows wire from the same
        # verified revision bytes used above. Never export a generic grant.
        capsule = canonical(_draft_capsule(revised,revised_pin,packet)) + b"\r\n"
        _need(len(capsule) <= _MAX_DRAFT)
        _load_draft(capsule)
        capsule_pin = digest(capsule)
        row = _lineage(project,original_pin,revised_pin,review_pin)
        row.update(wire_b64=b64encode(capsule).decode("ascii"),wire_sha256=capsule_pin,
                   wire_size=len(capsule))
        result = canonical(row)
        _need(len(result) <= _LIMIT)
        if retained_original is None:
            stop = _confirm(project,original_pin,revised_pin,review_pin)
        else:
            with guard(raw,installed_root,expected_entries=layout,personal_draft=True) as observed:
                _need(observed == seal and verify_retained(path,observed,project_id,old_binding) == kept)
            stop = _confirm(project,original_pin,revised_pin,review_pin,
                            original_result_context=dict(binding_sha256=old_binding,
                                                         observed_record_sha256=digest(kept[0])))

        def recheck(entries):
            with guard(raw,installed_root,expected_entries=entries,personal_draft=True) as observed:
                _need(observed == seal and monotonic() < stop
                      and _eligible_revision(source,installed_root,raw) == selected
                      and _identity(selected) == before)
                _need(_document(path/_PROJECT,_MAX_PROJECT) == project
                      and digest(canonical(_document(path/_DRAFT,_MAX_ENVELOPE))) == original_pin)
                if retained_original is not None:
                    _need(verify_retained(path,observed,project_id,old_binding) == kept
                          and _read_pinned(str(selected),revised_pin,installed_root,_MAX_INPUT) == revised
                          and _identity(selected) == before
                          and monotonic() < stop)
            if retained_original is not None:
                _need(monotonic() < stop)

        if retained_original is None:
            _publish(path,_REVISION,result,_LIMIT,layout,recheck)
        else:
            def still_live():
                _need(monotonic() < stop)
            _publish(path,_REVISION,result,_LIMIT,layout,recheck,before_effect=still_live)
        return {"status":"LOCAL_DRAFT_REVISION_RETAINED",**scope,"draft_sha256":capsule_pin,
                "revised_source_sha256":revised_pin,"review_sha256":review_pin}


def main(argv, *, installed_root, guard):
    try:
        result = operate(argv,installed_root,guard=guard)
    except _WriteUnknown:
        print(_UNKNOWN,file=sys.stderr)
        return 2
    except (Exception,KeyboardInterrupt):
        print(_HOLD,file=sys.stderr)
        return 2
    try:
        _emit(result)
    except (OSError,ValueError,KeyboardInterrupt):
        print(_UNKNOWN if argv[:1] == ["retain"] else _HOLD,file=sys.stderr)
        return 2
    return 0
