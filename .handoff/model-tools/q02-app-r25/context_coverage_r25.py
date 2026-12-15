"""Join the selected R23 attachment and its R22 W06 logical observation.

Only for the pinned W06 fixture schema. Two commits, NOT a transaction across
them. A cut between commits does not authorize a retry or a compensating write.
The caller owns selection permission, the original handle and independent pins.
"""
from dataclasses import dataclass
import json
import sqlite3

from context_reconcile_r24 import AttachPin, _active, pin_attachment, reconcile_attachment
from context_state_r23 import attach_selected_context
from distillflow.lifecycle import Lifecycle, key, text
from distillflow.meter import Meter
from distillflow.state import State, StateError, canonical, digest
from personal_read_r19 import HEX, NativeRead, need
from selected_native_context_r22 import PROFILE, observe_selected

_SOURCE = "q02-personal-fixture-r20"
_KIND = "logical_local_read"
HOLD = "HOLD_LOGICAL_COVERAGE_UNKNOWN"
MATCH = "MATCHED_HISTORICAL_LOGICAL_FRAGMENT_FIXTURE_ONLY"
_FAILURES = (StateError, sqlite3.Error, TypeError, ValueError, OSError, LookupError,
             OverflowError, RecursionError, AttributeError)


@dataclass(frozen=True)
class CoveragePin:
    attachment: AttachPin
    account: str
    write_seq: int
    meter_rev: int
    meter_sha256: str


def _valid_pin(pin):
    need(type(pin) is CoveragePin and type(pin.attachment) is AttachPin and text(pin.account)
         and type(pin.write_seq) is int and pin.write_seq >= 0 and
         type(pin.meter_rev) is int and pin.meter_rev >= 1 and
         type(pin.meter_sha256) is str and HEX.fullmatch(pin.meter_sha256), "PIN")
    a = pin.attachment
    need(all(type(x) is int and x >= 0 for x in (a.generation, a.pre_revision, a.acl_revision))
         and all(type(x) is str for x in (a.project, a.lineage, a.principal, a.intent_sha256)), "PIN")


def _reply(status):
    return dict(status=status, coverage_elsewhere="UNKNOWN", accepted=False,
                retry=False, independent=False, authorized=False, settlement=False)


def _load(raw):
    need(type(raw) is bytes, "STATE")
    data = json.loads(raw)
    need(canonical(data) == raw and type(data["rev"]) is int and data["rev"] > 0
         and type(data["observations"]) is dict and data["conflicts"] == [], "CONFLICT")
    return data


def _current(state, session, account):
    _active(state, session)
    raw, = state._db.execute("SELECT body FROM w04_state WHERE id=1").fetchone()
    data = _load(raw)
    profile = data["profile"]
    need(text(account) and account in profile["account_limits"] and
         session.project_id in profile["project_limits"], "UNBOUND")
    journal = state._db.execute("SELECT DISTINCT body FROM w04_journal WHERE seq=?",
                                (data["rev"],)).fetchall()
    need(journal == [(raw,)], "HEAD")
    return data


def _unique(data, selected, fingerprint, expected):
    # Meter keys include account. Same nonce under another account must not
    # be silently counted as one selected observation. No rows leave State.
    hits = []
    for identity, row in data["observations"].items():
        src, account, statement, event, kind = json.loads(identity)
        if (src == _SOURCE and statement == PROFILE and event == selected.plan.nonce
                and kind == _KIND) or row["body"].get("intent_sha256") == fingerprint:
            hits.append(identity)
    need(hits == expected, "AMBIGUOUS")


def pin_coverage(state, session, selected, account):
    """Caller retains this before a NEW loan. Not an authority or recovery token."""
    need(type(state) is State, "STATE")
    with state.authority._lock:
        attachment = pin_attachment(state, session, selected)
        fragment = "q02-fragment-" + selected.plan.nonce
        need(state._db.execute("SELECT 1 FROM command WHERE project=? AND id=? "
                "UNION ALL SELECT 1 FROM artifact WHERE project=? AND id=? LIMIT 1",
                (session.project_id, fragment) * 2).fetchone() is None, "EXISTING_ATTEMPT")
        data = _current(state, session, account)
        _unique(data, selected, attachment.intent_sha256, [])
        return CoveragePin(attachment, account, state._water(), data["rev"],
                           digest(canonical(data)))


def _attached(state, session, workspace, selected, pin, size, sha):
    result = reconcile_attachment(state, session, workspace=workspace, selected=selected,
                                  pin=pin.attachment, expected_returned=size, expected_digest=sha)
    need(result["status"] == "MATCHED_HISTORICAL_ATTACHMENT_FIXTURE_ONLY", "CAS")


def reconcile_coverage(state, session, *, workspace, selected, pin, expected_returned,
                       expected_digest):
    """Local historical evidence only. No source read, replay, observe or settlement."""
    try:
        need(type(state) is State, "STATE")
        _valid_pin(pin)
        with state.authority._lock:
            db = state._db
            epoch = db.execute("PRAGMA data_version").fetchone()
            _attached(state, session, workspace, selected, pin, expected_returned, expected_digest)
            current = _current(state, session, pin.account)
            need(state._water() >= pin.write_seq + 2 and current["rev"] > pin.meter_rev, "WATER")
            prior = db.execute("SELECT DISTINCT body FROM w04_journal WHERE seq=?",
                               (pin.meter_rev,)).fetchall()
            need(len(prior) == 1 and digest(prior[0][0]) == pin.meter_sha256, "PRIOR")
            data = _load(prior[0][0])
            intent = pin.attachment.intent_sha256
            _unique(data, selected, intent, [])
            need(data["rev"] == pin.meter_rev and data["profile"] == current["profile"],
                 "PROFILE")
            # Reconstruct the exact W06 canonical delta, not a key existence test.
            plan = selected.plan
            identity = key(_SOURCE, pin.account, PROFILE, plan.nonce, _KIND)
            body = dict(profile=PROFILE, scope="selected_owned_local_read", coverage_elsewhere="UNKNOWN",
                        intent_sha256=intent, offset=plan.offset, requested_bytes=plan.requested,
                        returned_bytes=expected_returned, returned_digest=expected_digest,
                        unit="application_bytes", acceptance=False, independent=False)
            row = dict(project=session.project_id, body=body, digest=digest(canonical(body)))
            data["observations"][identity] = row
            data["rev"] += 1
            original = db.execute("SELECT project,kind,event,acl_revision,body FROM w04_journal "
                                  "WHERE seq=?", (data["rev"],)).fetchall()
            need(original == [(session.project_id, "cost", "observation", pin.attachment.acl_revision,
                               canonical(data))], "OBSERVATION_DELTA")
            _unique(current, selected, intent, [identity])
            need(canonical(current["observations"][identity]) == canonical(row), "OBSERVATION")
            _active(state, session)
            need(epoch == db.execute("PRAGMA data_version").fetchone(), "CONCURRENT_CHANGE")
        return _reply(MATCH)
    except _FAILURES:
        return _reply(HOLD)


def attach_metered(state, session, *, workspace, selected, pin, owned_source):
    """Single new transfer. The caller vets the source; this consumes its handle.

    No observation on lost CAS reply. No settlement. Later reconciliation
    requires separately supplied expectations, never inferred from local state.
    """
    transferred = False
    try:
        need(type(state) is State and type(owned_source) is NativeRead, "INPUT")
        _valid_pin(pin)
        # Serialize this synchronous, already-open local fixture loan against W06
        # mutations via its existing reentrant lock. No cross-host exclusion.
        with state.authority._lock:
            need(pin_coverage(state, session, selected, pin.account) == pin, "DRIFT")
            transferred = True
            receipt = attach_selected_context(state, session, workspace=workspace,
                                              selected=selected, owned_source=owned_source)
            need(receipt["status"] == "ATTACHED_SELECTED_CONTEXT_FIXTURE_ONLY"
                 and state._water() == pin.write_seq + 1, "COMMIT")
            sha, = state._db.execute("SELECT digest FROM artifact WHERE project=? AND id=?",
                     (session.project_id, receipt["artifact_id"])).fetchone()
            size = receipt["observed_bytes"]
            _attached(state, session, workspace, selected, pin, size, sha)
            data = _current(state, session, pin.account)
            need(digest(canonical(data)) == pin.meter_sha256, "METER_DRIFT")
            args = dict(workspace=workspace, selected=selected,
                        expected_returned=size, expected_digest=sha)
            status = observe_selected(Meter(Lifecycle(state)), session, account=pin.account, **args)
            need(status["status"] == "recorded_not_settlement", "OBSERVATION")
            return reconcile_coverage(state, session, pin=pin, **args)
    except _FAILURES:
        if not transferred and type(owned_source) is NativeRead and owned_source.h:
            try:
                with owned_source:
                    pass
            except _FAILURES:
                return _reply("HOLD_SOURCE_CLOSE_UNKNOWN")
        return _reply(HOLD)
