"""Synthetic W11 same-send review using W04 and W07, not an admission.

The fixture reviewer holds expected occurrence scope and both digest pins
before receiving the candidate record or observer receipt. A separate
fixture collector must already be sealed. This does not create independent
production identities/custody, run work, establish actual physical tokens,
or authorize retry, release, or acceptance.
"""

import re

from .meter import IndependentCollector
from .r40_q01_observation import Dispatch, check_capture
from .state import StateError, digest

_ID = re.compile(r"fixture-[A-Za-z0-9_.:-]{1,80}", re.ASCII)
_SHA = re.compile(r"[a-f0-9]{64}", re.ASCII)
_MAX_REQUEST = 131072
_ARMS = ("baseline", "candidate")
_ROW = frozenset(("task", "pair", "arm", "contract", "event_id", "step", "source",
                  "revision", "acl_epoch", "action", "span", "tokens"))


def _exact(pattern, value):
    return type(value) is str and pattern.fullmatch(value) is not None


def review_fixture_send(*, collector, scope, dispatch, directory_sha256, observer_sha256,
                        observer_receipt, observed_body, candidate_event, step,
                        revision, acl_epoch):
    """Bind the same public synthetic send across scoped W04 and W07 packets.

    This deliberately accepts only fixture-named scope/identifiers, a public
    fixture body marker, and one single send with a request digest as source.
    Pins and expected scope are trusted fixture inputs; no code here establishes
    their independence, proves real observations, or even accepts file paths.
    """
    if type(collector) is not IndependentCollector:
        return dict(_hold(), reason="FIXTURE_SCOPE")
    return _review_fixture_data(reconcile=collector.reconcile, scope=scope, dispatch=dispatch,
                               directory_sha256=directory_sha256, observer_sha256=observer_sha256,
                               observer_receipt=observer_receipt, observed_body=observed_body,
                               candidate_event=candidate_event, step=step, revision=revision,
                               acl_epoch=acl_epoch)


def _hold():
    return dict(status="HOLD", formal_acceptance=False, authority_proven=False,
                execution_authorized=False, retry_authorized=False,
                release_authorized=False, physical_tokens=None)


def _review_fixture_data(*, reconcile, scope, dispatch, directory_sha256, observer_sha256,
                         observer_receipt, observed_body, candidate_event, step, revision,
                         acl_epoch, exact_observation=False):
    result = _hold()
    if (type(scope) is not tuple
            or len(scope) != 4 or not all(_exact(_ID, scope[i]) for i in (0, 1, 3))
            or type(scope[2]) is not str or scope[2] not in _ARMS
            or not _exact(_ID, step) or not _exact(_ID, revision)
            or type(acl_epoch) is not int or not 0 <= acl_epoch < (1 << 63)
            or type(dispatch) is not Dispatch or not _exact(_ID, dispatch.event)
            or type(dispatch.request) is not bytes or not 1 <= len(dispatch.request) <= _MAX_REQUEST
            or not dispatch.request.startswith(b"public-fixture:")
            or not _exact(_SHA, directory_sha256) or not _exact(_SHA, observer_sha256)):
        return dict(result, reason="FIXTURE_SCOPE")
    if (type(candidate_event) is not dict or candidate_event.keys() != _ROW
            or type(candidate_event["tokens"]) is not int
            or not 0 <= candidate_event["tokens"] < (1 << 63)):
        return dict(result, reason="FIXTURE_EVENT_UNKNOWN")
    expected = dict(zip(("task", "pair", "arm", "contract"), scope))
    expected.update(event_id=dispatch.event, step=step, action="send",
                    source=digest(dispatch.request), revision=revision, acl_epoch=acl_epoch,
                    span=[0, len(dispatch.request)], tokens=candidate_event["tokens"])
    # bool equals int in Python; do not silently accept that wire shape.
    if (any(type(candidate_event[k]) is not type(v) or candidate_event[k] != v
            for k, v in expected.items())
            or any(type(part) is not int for part in candidate_event["span"])):
        return dict(result, reason="EVENT_SCOPE_OR_WIRE_MISMATCH")
    try:
        meter = reconcile([expected])
    except (StateError, TypeError, ValueError, RecursionError, OverflowError):
        return dict(result, reason="SEALED_DIRECTORY_UNAVAILABLE")
    if (meter["directory_sha256"] != directory_sha256 or meter["scope"] != list(scope)
            or meter["comparison_eligible"] is not True or meter["issues"]
            or meter["physical_count"] != 1):
        return dict(result, reason="SEALED_DIRECTORY_MISMATCH")
    observer = check_capture((dispatch,), receipt=observer_receipt,
                             observer_pin=observer_sha256, received={dispatch.event: observed_body})
    if (observer["status"] != "PINNED_OBSERVATION_RECONCILED_NOT_QUALIFIED"
            or observer.get("events") != 1
            or (exact_observation and observer.get("duplicate_observations") != 0)):
        return dict(result, reason="OBSERVER_RECEIPT_MISMATCH")
    if observer["observer_reported_total"] != meter["known_tokens"]:
        return dict(result, reason="SCOPED_FIXTURE_COUNTER_DISAGREEMENT")
    return dict(result, status="FIXTURE_SEND_CORROBORATED_NOT_QUALIFIED",
                reason="SEALED_DIRECTORY_AND_PINNED_OBSERVER_MATCH")
