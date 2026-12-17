"""Bounded installed W12 reads over synthetic W02 State and W09 status.

A recorded command is not proof of execution or authorization. The opt-in
handoff view exports only static progress, never a task record or access grant.
"""
from dataclasses import dataclass
import sqlite3

from . import fixture_handoff
from .state import FixtureAuthority, State, StateError


@dataclass(frozen=True, repr=False)
class SelectedHandoff:
    """One task and the pin already retained from its trusted W09 stage return.

    This selector is not a credential. Its origin is the trusted SDK caller's
    responsibility; callers must never reconstruct a pin from a record being reviewed.
    """

    task_id: str
    expected_stage_sha256: str


_NEXT_STEP = {
    "SUSPENDED": "VIEW_ONLY",
    "HOLD_NO_REPLAY": "CHECK_MANUALLY",
    "FIXTURE_CONTINUED": "NO_ACTION",
    "UNAVAILABLE": "NONE",
}
_UNAVAILABLE_STATE = {"denied", "invalid_w09_task", "invalid_w09_history_record", "artifact_corrupt"}
_UNAVAILABLE_SQLITE = {sqlite3.SQLITE_CORRUPT, sqlite3.SQLITE_NOTADB}


def _progress(label):
    return {"schema_version": "1",
            "handoff_progress": {"status": label, "next_step": _NEXT_STEP[label],
                                 "synthetic_only": True}}


def _handoff_progress(core, session, selection):
    if type(core) is not State or type(core.authority) is not FixtureAuthority or type(selection) is not SelectedHandoff:
        return _progress("UNAVAILABLE")
    try:
        observed = fixture_handoff.status(core, session, task_id=selection.task_id,
                                          expected_stage_sha256=selection.expected_stage_sha256)
    except fixture_handoff.HandoffDenied:
        return _progress("UNAVAILABLE")
    except StateError as exc:
        if len(exc.args) == 1 and type(exc.args[0]) is str and exc.args[0] in _UNAVAILABLE_STATE:
            return _progress("UNAVAILABLE")
        raise
    except sqlite3.DatabaseError as exc:
        code = getattr(exc, "sqlite_errorcode", None)
        if type(code) is int and (code & 0xff) in _UNAVAILABLE_SQLITE:
            return _progress("UNAVAILABLE")
        raise

    # Do not forward the W09 result. These are display labels, not actions.
    label = observed["status"]
    if type(label) is not str or label not in _NEXT_STEP:
        return _progress("UNAVAILABLE")
    if observed.get("synthetic_only") is not True or observed.get("release") is not False:
        return _progress("UNAVAILABLE")
    return _progress(label)


def read_workspace_summary(core, session, selected_command=None, *, selected_handoff=None):
    """Read legacy metadata, or explicitly select one handoff for coarse progress.

    The handoff-only view does not read a revision, avoiding any implication of
    a shared snapshot. It never lists tasks or chooses one automatically.
    """
    if selected_handoff is not None:
        if selected_command is not None:
            return _progress("UNAVAILABLE")
        return _handoff_progress(core, session, selected_handoff)
    if type(core) is not State or type(core.authority) is not FixtureAuthority:
        raise StateError("workspace_scope")
    revision, own_record = core._workspace_metadata(session, selected_command)
    result = {"schema_version": "1", "revision": revision}
    if own_record is not None:
        result["command_recorded"] = own_record
    return result
