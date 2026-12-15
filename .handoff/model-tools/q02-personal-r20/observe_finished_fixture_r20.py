"""R19/R20 candidate read receipts to the W06 fixture-only Meter.observe interface."""
from distillflow.meter import Meter
from distillflow.state import Session
from personal_read_r19 import digest, inspect_isolated


def _types(meter, session):
    if type(meter) is not Meter or type(session) is not Session:
        raise TypeError("W06 fixture meter and session required")


def _emit(meter, session, account, plan, expected_digest, state, intent_sha256):
    body = dict(profile=state["profile"], scope="selected_owned_local_read",
                coverage_elsewhere="UNKNOWN", intent_sha256=intent_sha256,
                offset=plan.offset, requested_bytes=plan.requested,
                returned_bytes=state["returned"], returned_digest=expected_digest,
                unit="application_bytes", acceptance=False, independent=False)
    observed = meter.observe(session, source="q02-personal-fixture-r20", account=account,
                             statement=state["profile"], event_id=plan.nonce,
                             kind="logical_local_read", body=body)
    return {"status":observed,"meter_called":True}


def _hold():
    return {"status":"HOLD_UNVERIFIED_TERMINAL","meter_called":False}


def observe_finished_fixture(meter, session, *, account, workspace, plan,
                             expected_returned, expected_digest):
    """Does not read the source again, issue authority, or invoke settlement."""
    _types(meter, session)
    state = inspect_isolated(workspace, plan, expected_returned, expected_digest)
    if state["status"] != "MATCHED_ISOLATED_ONLY":
        return _hold()
    return _emit(meter, session, account, plan, expected_digest, state, digest(plan.check()))


def observe_finished_held_fixture(meter, session, *, account, workspace, plan, pin,
                                  expected_returned, expected_digest):
    """Keep the new 0.2 draft receipt in its own evidence scope."""
    from held_read_r20 import inspect_held
    _types(meter, session)
    state = inspect_held(workspace, plan, pin, expected_returned, expected_digest)
    if state["status"] != "MATCHED_HELD_DRAFT_ONLY":
        return _hold()
    return _emit(meter, session, account, plan, expected_digest, state, state["intent_sha256"])
