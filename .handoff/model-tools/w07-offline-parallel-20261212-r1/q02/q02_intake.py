"""Q02 offline intake: reject mixups before (never instead of) independent verification.
Inputs are caller-supplied bytes, never file paths. No ETL parser, signing or live actions.
Archive references: ff001746 (dry read), c7990a3 (R2 STOP provenance).
"""
import json
import re
from hashlib import sha256

MAX_BYTES = 2097152
DRY = "ff0b1be7e70db98d94a075194e584ef414dce676a275fa0c1c1065e7e8e1575e"
FIELDS = ("attempt", "boot", "generation", "object", "producer", "custodian",
          "observer", "authorization", "stop_record", "payload", "signature_ref")


def digest(b):
    return sha256(b).hexdigest()


def inspect(manifest, pin, sealed, readback):
    """Local comparison only; pin origin, signatures and Windows isolation remain unknown."""
    def verdict(reason):
        return dict(reason=reason, gate="HOLD_NOT_ARMABLE", authenticated=False,
                    accepted=False, retry=False, arm=False, stopEffect="UNVERIFIED")

    if type(manifest) is not bytes or not 0 < len(manifest) <= 16384:
        return verdict("MANIFEST_SIZE")
    if digest(manifest) == DRY:
        return verdict("ARCHIVED_DRY_ONLY")
    if type(pin) is not bytes or not 0 < len(pin) <= 16384:
        return verdict("PIN_SIZE")
    try:
        m, p = (json.loads(b.decode("ascii")) for b in (manifest, pin))
        for r, b in ((m, manifest), (p, pin)):
            if type(r) is not dict or set(r) != set(FIELDS) | {"schema"}:
                return verdict("SCHEMA")
            if r["schema"] != "Q02.sealed_refs.v1" or any(
                type(r[k]) is not str or not re.fullmatch("[0-9a-f]{64}", r[k])
                or r[k] == "0" * 64 for k in FIELDS
            ):
                return verdict("SCHEMA")
            if json.dumps(r, sort_keys=True, separators=(",", ":")).encode() != b:
                return verdict("NONCANONICAL")
    except (ValueError, RecursionError):
        return verdict("PARSE")
    if m != p:
        return verdict("PIN_MISMATCH")
    if len({m[k] for k in ("producer", "custodian", "observer")}) != 3:
        return verdict("ROLE_ALIAS")
    if any(type(b) is not bytes or not b for b in (sealed, readback)):
        return verdict("NO_BYTES")
    if len(sealed) > MAX_BYTES or len(readback) > MAX_BYTES:
        return verdict("BYTE_LIMIT")
    if digest(sealed) == DRY:
        return verdict("ARCHIVED_DRY_ONLY")
    if digest(sealed) != m["payload"] or sealed != readback:
        return verdict("BYTE_MISMATCH")
    return verdict("CONSISTENT_BYTES_ONLY")
