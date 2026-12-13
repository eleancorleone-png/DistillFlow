"""Inactive verifier for separately verified evidence, never for grants or host actions."""
import hashlib
import hmac
import json
import re

REQUIRED = {
    "scope_already_authorized",
    "observer_target_same_account_from_os",
    "observer_not_controlled_by_role",
    "protected_observer_image_and_configuration",
    "exact_held_process_primary_token_query_only",
    "fresh_observation_at_named_gate",
    "independent_original_custody_and_readback",
}
LIMIT = 4096

def _digest(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None

def _unique(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate field")
        out[key] = value
    return out

def check(scope_pin, independent_pins, records):
    """Check an evidence join for ONE role and ONE gate.

    scope_pin must come from a separately authenticated scope binding host epoch,
    generation, attempt, release, role, held process instance and observation gate.
    independent_pins is provided only by a trusted upstream verifier, not the
    worker or these records. Each pin means its exact bytes came from the
    designated qualified verifier of that named condition for this exact scope
    and the retained source original was independently read, not self-reported.
    This function checks none of those source facts. It reads no OS resources.
    """
    result = {"status": "HOLD", "authorized": False, "qualified": False}
    if (not _digest(scope_pin) or type(independent_pins) is not dict
            or type(records) is not dict or set(independent_pins) != REQUIRED
            or set(records) != REQUIRED):
        return result
    for key in sorted(REQUIRED):
        raw = records[key]
        pin = independent_pins[key]
        if (type(raw) is not bytes or not 1 <= len(raw) <= LIMIT
                or not _digest(pin)
                or not hmac.compare_digest(hashlib.sha256(raw).hexdigest(), pin)):
            return result
        try:
            value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
        except (ValueError, RecursionError):
            return result
        if (type(value) is not dict or set(value) !=
                {"scope_sha256", "check", "state", "evidence_kind"}
                or value["scope_sha256"] != scope_pin
                or value["check"] != key
                or value["state"] != "verified"
                or value["evidence_kind"] != "actual_native"):
            return result
    return {"status": "MATCHES_INDEPENDENT_PINS_ONLY",
            "authorized": False, "qualified": False}
