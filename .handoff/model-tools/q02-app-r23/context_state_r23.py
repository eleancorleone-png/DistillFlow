"""W06 context attachment of one authorized selected ordinary-file fragment.

W06's fixture authority applies to the journal, not to filesystem selection.
The upstream caller still owns and vets the original scope and open object.
"""
import sqlite3
import sys
from distillflow.contracts import Command
from distillflow.state import Session, State, StateError
from personal_read_r19 import NativeRead
from selected_native_context_r22 import (Selection, fixture_project_scope, take_selected_bytes)

_CONTENT = "application/vnd.distillflow.context-fragment"

def _held(status):
    return dict(status=status, acceptance=False, dispatched=False, retry=False,
                coverage_elsewhere="UNKNOWN")

class _EarlyCloseUnknown(Exception):
    pass


def attach_selected_context(state, session, *, workspace, selected, owned_source):
    """Transfer the source and attach to the exact W06 project via its CAS command."""
    try:
        return _attach(state,session,workspace=workspace,selected=selected,owned_source=owned_source)
    except _EarlyCloseUnknown:
        return _held("HOLD_SOURCE_CLOSE_UNKNOWN")


def _attach(state, session, *, workspace, selected, owned_source):
    transferred=False
    try:
        if (type(state) is not State or type(session) is not Session or
                type(selected) is not Selection or
                selected.project_scope!=fixture_project_scope(session)):
            return _held("HOLD_PROJECT_SCOPE")
        authority=state.authority
        # The original loan remains externally admitted; State checks aren't a file grant.
        with authority._lock:
            revision=state.revision(session)
            authority.require(session,"write")
            state._assert_writer()
            epoch=authority.acl_revision
        transferred=True
        witness,data=take_selected_bytes(workspace,selected,owned_source)
        if data is None:
            return _held("HOLD_SELECTED_READ_OR_TERMINAL")
        # Check current project rights and generation/CAS again before storing any bytes.
        # W06 submit performs SQLite transaction and its own commit recheck.
        key="q02-fragment-"+selected.plan.nonce
        with authority._lock:
            if authority.acl_revision!=epoch or state.revision(session)!=revision:
                return _held("HOLD_STALE_PROJECT")
            authority.require(session,"write")
            result=state.submit(session,Command("1",key,session.principal_id,session.project_id,
                str(revision),"put_artifact",dict(id=key,bytes_hex=data.hex(),content_type=_CONTENT,
                    source=witness["profile"]+":"+witness["intent_sha256"],
                    retention_class="synthetic_local_only")))
        return dict(status="ATTACHED_SELECTED_CONTEXT_FIXTURE_ONLY",artifact_id=key,
                    observed_bytes=len(data), revision=result["revision"],acceptance=False,
                    dispatched=False,retry=False,coverage_elsewhere="UNKNOWN")
    except (StateError,sqlite3.Error,OSError,ValueError,TypeError):
        return _held("HOLD_CONTEXT_OR_COMMIT_UNKNOWN")
    finally:
        if not transferred and type(owned_source) is NativeRead and owned_source.h:
            # Fail closed on uncertain cleanup instead of exposing any bytes.
            unwinding = sys.exc_info()[0] is not None
            try:
                with owned_source:
                    pass
            except (OSError,ValueError) as exc:
                if not unwinding:
                    raise _EarlyCloseUnknown() from exc
