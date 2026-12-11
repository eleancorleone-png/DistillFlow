"""Pure synthetic CAR witness oracle. No transport, trust bootstrap, or authority."""
from dataclasses import dataclass
from hashlib import sha256


@dataclass(frozen=True)
class Scope:
    source: str
    ledger: str
    snapshot: str
    effect_slot: str


@dataclass(frozen=True)
class Binding:
    scope: Scope
    writer: str
    observer: str
    attempt: str
    request: str
    row_id: str
    byte_length: int
    sha256_hex: str
    effect_observation_source: str


@dataclass(frozen=True)
class Row:
    scope: Scope
    writer: str
    attempt: str
    request: str
    row_id: str
    original_bytes: bytes
    custody: str


@dataclass(frozen=True)
class EffectObservation:
    scope: Scope
    source: str
    count: int | None


@dataclass(frozen=True)
class Read:
    scope: Scope
    observer: str
    role: str
    permission: str
    available: bool
    complete: bool
    query_kind: str
    rows: tuple[Row, ...]
    effect: EffectObservation | None


def verdict(pin: Binding, read: Read) -> str:
    # Every attestation in this model is just synthetic input, never a claim
    # about a real ledger, principal, query, or original source.
    if read.available is not True or read.permission != "read_only_active":
        return "HOLD_READ_UNAVAILABLE"
    if (not pin.writer or not pin.observer or pin.writer == pin.observer
            or read.observer != pin.observer or read.role != "observer"):
        return "HOLD_ROLE"
    if (read.scope != pin.scope
            or not all((pin.scope.source, pin.scope.ledger,
                        pin.scope.snapshot, pin.scope.effect_slot))):
        return "HOLD_SCOPE"
    if read.complete is not True or read.query_kind != "whole_effect_slot":
        return "HOLD_QUERY"
    effect = read.effect
    if (effect is None or effect.scope != pin.scope
            or not pin.effect_observation_source
            or pin.effect_observation_source == pin.scope.source
            or effect.source != pin.effect_observation_source):
        return "HOLD_EFFECT_OBSERVATION"
    if type(effect.count) is not int or effect.count != 1:
        return "HOLD_EFFECT_COUNT"
    if len(read.rows) != 1:
        return "HOLD_RECEIPT_CARDINALITY"
    row, = read.rows
    if (row.scope != pin.scope or not all((pin.attempt, pin.request, pin.row_id))
            or (row.writer, row.attempt, row.request, row.row_id)
            != (pin.writer, pin.attempt, pin.request, pin.row_id)):
        return "HOLD_BINDING"
    if row.custody != "ORIGINAL":
        return "HOLD_CUSTODY"
    if (type(row.original_bytes) is not bytes
            or len(row.original_bytes) != pin.byte_length
            or sha256(row.original_bytes).hexdigest() != pin.sha256_hex):
        return "HOLD_ORIGINAL_BYTES"
    return "SYNTHETIC_WITNESS_MATCH"
