"""Read-only product bridge between R39 context receipts and Q01 captures.

An independently retained digest binds receipt bytes, not observer identity.
This join is not a qualified native measurement, ACK admission or authority
bootstrap. Provider counters and observer-reported categories remain separate.
"""
from hashlib import sha256
from hmac import compare_digest
import json
import re
from sqlite3 import Error as SQLiteError

from ._ollama import InferenceError, _unique
from .cross_turn import PreparedTurn
from .deepseek import DeepSeek
from .local_context import LocalContextError
from .r40_q01_observation import Dispatch, check_capture
from .turn_reuse import Hold
from .usage_reconciliation import reconcile_usage


_HEX = re.compile(r"[0-9a-f]{64}")


def reconcile_q01_context(turn, provider, *, attempt_id, event, receipt,
                          observer_pin, association, association_pin, observed_body,
                          authority_sha256, tokenizer_sha256, renderer_sha256):
    """Join one *completed* persisted R34 attempt to a separately observed body.

    All supplied hashes are expected values from the calling operator's
    retained evidence. The association artifact must come from a separately
    authorized observer or intake, not an application-created copy. If
    either lane is uncertain, keep HOLD; never resend or alter the ledger.
    """
    hold = dict(status="HOLD", native_gate_accepted=False, physical_tokens=None,
                provider_reported=None, observation=None)
    if type(turn) is not PreparedTurn or type(provider) is not DeepSeek:
        return dict(hold, reason="PRODUCT_SCOPE")
    if type(event) is not str or not 1 <= len(event) <= 96:
        return dict(hold, reason="OBSERVATION_EVENT")
    if type(observed_body) is not bytes or not 1 <= len(observed_body) <= 131072:
        return dict(hold, reason="OBSERVED_BODY")
    try:
        trace = turn.reconcile_context(provider, attempt_id=attempt_id)
        if trace["status"] != "BOUND_TO_PROVIDER_COMPLETION" or trace["provider_requests"] != 1:
            reason = "ATTEMPT_UNCERTAIN_OR_NOT_DISPATCHED"
            if (trace["status"] == "HOLD_USAGE_RECONCILIATION"
                    and trace["context_evidence_status"] == "BOUND_TO_PROVIDER_COMPLETION"
                    and trace["context_evidence_complete"] is True
                    and trace["usage_receipt_binding"] is False
                    and trace["attempt_id"] == attempt_id
                    and type(trace["provider_requests"]) is int
                    and trace["provider_requests"] == 1):
                usage = trace["usage_evidence"]
                if (usage["status"] == "HOLD" and usage["complete"] is False
                        and usage.get("attempts") == [dict(attempt_id=attempt_id,
                                                          status="PROVIDER_ID_CONFLICT")]):
                    reason = "PROVIDER_ID_CONFLICT"
            return dict(hold, reason=reason)
        labels = tuple(x[0] for x in turn._selection)
        with turn._session._grant("read", labels) as granted:
            if granted is not True:
                raise Hold("CURRENT_EVIDENCE_READ_NOT_AUTHORIZED")
            usage = reconcile_usage(provider, attempt_ids=(attempt_id,))
            row, = usage["attempts"]
            if not usage["complete"]:
                return dict(hold, reason=row["status"])
            if (row["result_sha256"] != trace["provider_raw_result_sha256"]
                    or row["request_sha256"] != trace["binding"]["request_sha256"]):
                raise Hold("HISTORY_CHANGED")
    except (Hold, InferenceError, LocalContextError, SQLiteError, OSError, ValueError, KeyError):
        return dict(hold, reason="CURRENT_AUTHORITY_OR_CONTEXT_BINDING")
    binding = trace["binding"]
    if (len(observed_body) != binding["request_bytes"]
            or sha256(observed_body).hexdigest() != binding["request_sha256"]):
        return dict(hold, reason="OBSERVED_BODY_NOT_BOUND")
    # Byte equality alone cannot distinguish separate sends of an identical
    # request. Check the observer's independently retained event association.
    try:
        if (type(association) is not bytes or not 1 <= len(association) <= 4096
                or type(association_pin) is not str or not _HEX.fullmatch(association_pin)
                or not compare_digest(sha256(association).hexdigest(), association_pin)):
            return dict(hold, reason="UNPINNED_OCCURRENCE")
        expected = dict(profile="Q01-OBSERVER-ATTEMPT-ASSOCIATION/1",
            event=event, attempt_id=attempt_id, request_sha256=binding["request_sha256"],
            provider_id_sha256=row["provider_id_sha256"], observation_sha256=observer_pin)
        if json.loads(association.decode("utf-8"),object_pairs_hook=_unique) != expected:
            return dict(hold, reason="OBSERVATION_OCCURRENCE_MISMATCH")
    except (KeyError, TypeError, ValueError, RecursionError):
        return dict(hold, reason="OBSERVATION_OCCURRENCE_MISMATCH")
    dispatch = Dispatch(event, observed_body, authority_sha256, tokenizer_sha256, renderer_sha256)
    observed = check_capture((dispatch,), receipt=receipt, observer_pin=observer_pin,
                             received={event: observed_body})
    if observed["status"] != "PINNED_OBSERVATION_RECONCILED_NOT_QUALIFIED":
        return dict(hold, reason=observed.get("reason", "CAPTURE_HOLD"))
    return dict(hold, status="READ_SEND_AND_PINNED_OBSERVATION_BOUND_NOT_QUALIFIED",
                request_sha256=binding["request_sha256"],
                logical_coordinates_sha256=trace["coordinate_sha256"],
                logical_context_bytes=trace["logical_bytes"],
                provider_reported=row["usage"], observation=observed)

