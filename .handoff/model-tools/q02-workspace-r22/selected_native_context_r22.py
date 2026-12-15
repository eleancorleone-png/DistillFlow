"""Candidate app seam for an explicitly selected, already opened local object.

A trusted caller transfers its dedicated NativeRead and separately pinned exact
selection. This is not discovery, whole-BLOB access, receipt authority or replay.
"""
from dataclasses import asdict, dataclass
from pathlib import Path
from held_acl_r20 import Sample, compare_held_boundary
from held_read_r20 import intent as validate_v20_intent
from personal_read_r19 import (NativeRead, RECORD_LIMIT, HEX, MAX_AGE_NS,
                               append_once, digest, gate_time, need, read_record, scoped_directory, wire)

PROFILE = "Q02.PERSONAL.SELECTED-CONTEXT.R22-DRAFT"

@dataclass(frozen=True)
class Selection:
    project_scope: str
    plan: object
    pin: Sample

def _intent(sel):
    need(type(sel) is Selection and type(sel.project_scope) is str and
         HEX.fullmatch(sel.project_scope) and int(sel.project_scope,16), "SELECTION_SCOPE")
    validate_v20_intent(sel.plan,sel.pin)
    obj=dict(profile=PROFILE, selected_scope=sel.project_scope, plan=asdict(sel.plan),
             descriptor=sel.pin.descriptor_sha256)
    need(len(wire(obj))<=RECORD_LIMIT,"INTENT_TOO_LARGE")
    return obj

def _claim(prior, returned, body_digest):
    return dict(intent_sha256=digest(wire(prior)),returned=returned,bytes_sha256=body_digest)

def _status(name, **kw):
    return dict(status=name,profile=PROFILE,coverage_elsewhere="UNKNOWN",
                authority=False,retry=False,accepted=False,**kw)

def take_selected_bytes(workspace, selected, owned_source):
    """Return actual bytes after closing the owned input and appending its local terminal."""
    if type(owned_source) is not NativeRead or not owned_source.h:
        return _status("HOLD_NO_OWNED_SOURCE"), None
    stage="HOLD_BEFORE_INTENT"
    try:
        # Own cleanup even when plan or duplicate state is rejected.
        with owned_source as src:
            prior=_intent(selected)
            plan=selected.plan
            need(not src.spent,"SOURCE_ALREADY_SPENT")
            root=scoped_directory(Path(workspace))
            began=gate_time(plan,0)
            box=root/plan.nonce
            stage="HOLD_EXISTS_OR_INACCESSIBLE"
            box.mkdir(exist_ok=False)
            stage="HOLD_RECONCILE_ONLY"
            append_once(box/"intent.json",prior)
            compare_held_boundary(src.h,selected.pin)
            before=gate_time(plan,began)
            body=src.one_read(plan.offset,plan.requested)
            compare_held_boundary(src.h,selected.pin)
            after=gate_time(plan,before)
        closed=gate_time(plan,after)
        claim=_claim(prior,len(body),digest(body))
        append_once(box/"terminal.json",dict(claim,before_ns=before,after_ns=after,closed_ns=closed))
        return _status("SELECTED_CONTEXT_DRAFT_ONLY",**claim), body
    except (OSError,ValueError,TypeError):
        return _status(stage), None


def run_selected_once(workspace,selected,owned_source):
    return take_selected_bytes(workspace,selected,owned_source)[0]


def inspect_selected(workspace,selected,expected_returned,expected_digest):
    """Metadata-only check of completed evidence, not runtime independence."""
    try:
        prior=_intent(selected)
        plan=selected.plan
        need(type(expected_returned) is int and 0<=expected_returned<=plan.requested and
             type(expected_digest) is str and HEX.fullmatch(expected_digest),"EXPECTATION")
        box=scoped_directory(scoped_directory(Path(workspace))/plan.nonce)
        need(wire(read_record(box/"intent.json"))==wire(prior),"WRONG_INTENT")
        claim=_claim(prior,expected_returned,expected_digest)
        tail=read_record(box/"terminal.json")
        names=("before_ns","after_ns","closed_ns")
        need(set(tail)==set(claim)|set(names) and all(type(tail[k]) is type(v) and tail[k]==v
                                             for k,v in claim.items()),"WRONG_TERMINAL")
        a,b,c=[tail[x] for x in names]
        need(all(type(v) is int for v in (a,b,c)) and 0<a<=b<=c<plan.until_ns and
             plan.until_ns-a<=MAX_AGE_NS,"WRONG_WINDOW")
        return _status("MATCHED_CONTEXT_DRAFT_ONLY",**claim)
    except (OSError,ValueError,TypeError):
        return _status("HOLD_UNVERIFIED_TERMINAL")

def fixture_project_scope(session):
    """Logical same-project write binding; not a protected enrollment assertion."""
    from distillflow.state import Session
    need(type(session) is Session and type(session.project_id) is str and bool(session.project_id),
         "PROJECT_SCOPE_REQUIRED")
    return digest(wire({"profile":PROFILE,"fixture_project_id":session.project_id}))

def observe_selected(meter,session,*,account,workspace,selected,expected_returned,expected_digest):
    from observe_finished_fixture_r20 import _types,_emit
    _types(meter,session)
    if type(selected) is not Selection or selected.project_scope!=fixture_project_scope(session):
        return {"status":"HOLD_DIFFERENT_PROJECT_SCOPE","meter_called":False}
    result=inspect_selected(workspace,selected,expected_returned,expected_digest)
    if result["status"]!="MATCHED_CONTEXT_DRAFT_ONLY":
        return {"status":"HOLD_UNVERIFIED_TERMINAL","meter_called":False}
    return _emit(meter,session,account,selected.plan,expected_digest,result,result["intent_sha256"])
