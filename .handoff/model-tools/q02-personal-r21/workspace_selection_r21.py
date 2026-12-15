"""Explicit single owned selection for the Personal draft; not discovery or production."""
from dataclasses import dataclass
from sqlite3 import Error as SqliteError
from distillflow.state import StateError
from held_read_r20 import intent, run_held
from observe_finished_fixture_r20 import _types, observe_finished_held_fixture
from personal_read_r19 import HEX, MARKER

OWNED = "selected_owned_local_fixture"

@dataclass(frozen=True)
class Selection:
    channel: str
    resource: str
    offset: int
    requested: int

def _out(status, read="NOT_STARTED", meter=False):
    return dict(status=status, read=read, meter_called=meter, synthetic=True,
                actual_app_scope=OWNED, coverage_elsewhere="UNKNOWN", accepted=False,
                production=False, physical_io_measured=False, retry=False)

def run_selected(workspace, proposals, *, plan, pin, meter, session, account,
                 expected_returned, expected_digest):
    """A dependency proposal is not authority and does not trigger fallback reads."""
    if type(proposals) is not tuple or len(proposals) != 1 or type(proposals[0]) is not Selection:
        return _out("HOLD_UNCOVERED_SELECTION")
    row = proposals[0]
    if (type(row.channel) is not str or row.channel != OWNED or
            type(row.resource) is not str or row.resource != MARKER or
            type(row.offset) is not int or type(row.requested) is not int):
        return _out("HOLD_UNCOVERED_SELECTION")
    try:
        _types(meter, session)
        intent(plan, pin)
        if ((row.offset, row.requested) != (plan.offset, plan.requested) or
                type(account) is not str or not account.strip() or len(account) > 128 or
                type(expected_returned) is not int or not 0 <= expected_returned <= plan.requested or
                type(expected_digest) is not str or not HEX.fullmatch(expected_digest)):
            return _out("HOLD_SELECTION_OR_EXPECTATION")
    except (TypeError, OSError, ValueError):
        return _out("HOLD_SELECTION_OR_EXPECTATION")
    read = run_held(workspace, plan, pin)
    if read["status"] != "HELD_BOUNDARY_CANDIDATE_ONLY":
        return _out(read["status"], "NO_QUALIFYING_TERMINAL")
    try:
        observed = observe_finished_held_fixture(meter, session, account=account,
                        workspace=workspace, plan=plan, pin=pin,
                        expected_returned=expected_returned, expected_digest=expected_digest)
    except (TypeError, ValueError, OSError, RuntimeError, StateError, SqliteError):
        return _out("HOLD_OBSERVATION_UNKNOWN", "HELD_DRAFT_ONLY", "UNKNOWN")
    return _out(observed["status"], "HELD_DRAFT_ONLY", observed["meter_called"])
