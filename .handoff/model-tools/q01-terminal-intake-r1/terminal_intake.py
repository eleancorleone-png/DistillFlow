"""Read-only Q01 terminal byte intake. No native operations or authorization."""
from hashlib import sha256
from hmac import compare_digest
from typing import NamedTuple

SIZE = 116
MAX_BYTES = 8192

class Expected(NamedTuple):
    attempt_nonce: bytes
    terminal_sha256: bytes
    raw_sender_ack_sha256: bytes

def terminal_shape(raw):
    if type(raw) is not bytes or len(raw) != SIZE:
        return False
    if raw[:8] != b"Q01END02" or not all(any(raw[a:b]) for a,b in ((8,24),(40,72),(84,116))):
        return False
    ack, end, app = (int.from_bytes(raw[p:p+8],"little") for p in (24,32,72))
    size = int.from_bytes(raw[80:84],"little")
    return 0 < ack < app <= end and 0 < size <= MAX_BYTES

def inspect(raw, raw_sender_ack, expected):
    def hold(reason):
        return dict(reason=reason, status="HOLD_NO_LINK", authority=False,
                    linked=False, dispatch=False, retry=False, cleanup_proven=False)
    if type(expected) is not Expected or not all(
        type(x) is bytes and len(x)==n and any(x) for x,n in zip(expected,(16,32,32))
    ):
        return hold("missing_expected_pin")
    if not terminal_shape(raw):
        return hold("terminal_shape")
    if not compare_digest(raw[8:24],expected.attempt_nonce):
        return hold("terminal_attempt_mismatch")
    if not compare_digest(sha256(raw).digest(),expected.terminal_sha256):
        return hold("terminal_bytes_mismatch")
    # Opaque sender bytes: no inference from a control ACK, label or candidate digest.
    # 64 KiB is a diagnostic safety cap, not a protocol limit.
    if type(raw_sender_ack) is not bytes or not 0<len(raw_sender_ack)<=65536:
        return hold("missing_or_oversized_raw_sender_ack")
    if not compare_digest(sha256(raw_sender_ack).digest(),expected.raw_sender_ack_sha256):
        return hold("sender_ack_bytes_mismatch")
    return hold("caller_pins_match_only_not_provenance")
