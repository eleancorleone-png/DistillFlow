"""Q04 post-enrollment read-only candidate, not an enrollment or launch route.

Only synthetic R4b packets. A trusted host owns any read lease and supplies
the fixed ports and independent expected pins. There is no selector, account,
grant creation, retry, storage, consumption or effect method here. The tests
use in-memory ports only. Neither a matching cut nor #17 pins authenticate
the principals, the historical source, a live grant or the OS outcome.
"""
from dataclasses import dataclass
from hashlib import sha256
from typing import Protocol

import nc05_consume as issuer
import nc05_readiness as ready
from nc05_release import FIXED
import preparation as p
import preregistration_join as prior
from q04_private_original import Binding, _valid as valid_binding, verify


@dataclass(frozen=True, repr=False, slots=True)
class Cut:
    """Separately retained *current* references, not R4b's historical head."""
    context: str
    challenge: str
    authority_head: str
    revocation_head: str


@dataclass(frozen=True, repr=False, slots=True)
class Reading:
    cut: Cut
    registration: str
    authorization: str
    tick: int


class ReadPorts(Protocol):
    """Borrowed, fixed, read-only, no arguments. Owner retains cleanup duty."""
    def before(self) -> Reading: ...
    def registrar_enroll(self) -> tuple[Binding, bytes]: ...
    def issuer_grant(self) -> tuple[Binding, bytes]: ...
    def custody_ready(self) -> tuple[Binding, bytes]: ...
    def observer_arm(self) -> tuple[Binding, bytes]: ...
    def confirm(self) -> Reading: ...


STAGES = ("registrar.enroll", "I.grant", "K.ready", "W.arm")


def fixture_context(packet, pins, readiness, records):
    """Freeze separately BEFORE readback. Comparison profile, not a wire ABI.

    #17 numeric issuer generation is not the readiness generation digest.
    Host/boot and readiness source are carrier pins, not R4b metadata labels.
    Keep independent references bound together rather than invent conversions.
    """
    if (type(packet) is not bytes or not 0 < len(packet) <= p.SIZE
            or type(readiness) is not tuple or len(readiness) != len(ready.FIELDS)
            or not all(p.pin(x) for x in readiness) or type(records) is not tuple
            or len(records) != len(STAGES)):
        raise ValueError("shape")
    binding = issuer._binding(pins)
    r = dict(zip(ready.FIELDS, readiness))
    for key, value in (("attempt", pins.attempt), ("manifest", pins.release),
                       ("host_boot", pins.host_epoch), ("enrollment", pins.registration),
                       ("issuer", pins.issuer), ("executor", pins.executor),
                       ("custodian", pins.custodian), ("observer", pins.observer)):
        if r[key] != value.hex():
            raise ValueError("scope")
    slots = []
    for stage, pin in zip(STAGES, records):
        if (not valid_binding(pin) or pin.stage != stage or pin.task != FIXED["operation"]
                or pin.attempt != r["attempt"] or not p.pin(pin.sha256)):
            raise ValueError("slot")
        slots.append((pin.stage, pin.role, pin.source, pin.sha256, pin.size, pin.kind, pin.access))
    if (records[0].sha256 != pins.registration.hex() or records[1].sha256 != pins.grant_hash.hex()
            or len({x.sha256 for x in records}) != len(STAGES)):
        raise ValueError("record")
    return p.identity(["NC05.synthetic.readiness.v1", sha256(packet).hexdigest(),
                       binding.hex(), readiness, slots])


def _valid(cut):
    return type(cut) is Cut and all(p.pin(v) for v in (
        cut.context, cut.challenge, cut.authority_head, cut.revocation_head))


def _current(reading, expected, pins):
    return (type(reading) is Reading and _valid(reading.cut) and reading.cut == expected
            and type(reading.registration) is str and reading.registration == "REGISTERED_REFERENCE_ONLY"
            and type(reading.authorization) is str and reading.authorization == "UNREVOKED_REFERENCE_ONLY"
            and type(reading.tick) is int and pins.not_before <= reading.tick < pins.expires)


def _triple(expected, pair):
    if type(pair) is not tuple or len(pair) != 2:
        raise ValueError("read port")
    return expected, pair[0], pair[1]


def compare(packet, common, projections, descriptor, expected, *,
            pins, readiness, records, current, ports: ReadPorts):
    """Join pre-registration history, then already-held B1 records on one cut.

    No K/W record is required by the R4b *first enrollment* stage. This
    separate diagnostic runs only for an already prepared synthetic attempt.
    """
    held = prior._hold
    previous = prior.compare(packet, common, projections, descriptor, expected)
    if previous["reason"] != "HOLD_SYNTHETIC_PREREGISTRATION_MATCH_ONLY":
        return previous
    try:
        context = fixture_context(packet, pins, readiness, records)
        if (pins.release.hex() != expected.candidate_sha256
                or pins.attempt.hex() == expected.attempt_ref):
            return held("HOLD_ATTEMPT_SCOPE")
        if not _valid(current) or current.context != context:
            return held("HOLD_CURRENT_CUT")
    except (TypeError, ValueError, AttributeError, RecursionError):
        return held("HOLD_READINESS_PINS")
    try:
        start = ports.before()
        if not _current(start, current, pins):
            return held("HOLD_CURRENT_UNCONFIRMED")
        if verify(*_triple(records[0], ports.registrar_enroll()))["status"] != "exact_unstaged":
            return held("HOLD_REGISTRATION_READBACK")
        if verify(*_triple(records[1], ports.issuer_grant()))["status"] != "exact_unstaged":
            return held("HOLD_GRANT_READBACK")
        custody = _triple(records[2], ports.custody_ready())
        # Do not touch W if K already failed. The pair check reuses only
        # the retained bytes, never a second read from either port.
        try:
            k = ready._read(custody, "K.ready", dict(zip(ready.FIELDS, readiness)), {"mode"})
            if k["mode"] != "protected_slot_held" or not pins.not_before <= k["tick"] < start.tick:
                return held("HOLD_READY_PAIR")
        except (TypeError, ValueError, KeyError, RecursionError):
            return held("HOLD_READY_PAIR")
        observer = _triple(records[3], ports.observer_arm())
        window = (pins.not_before, start.tick, pins.expires)
        if ready.inspect_readiness(readiness, window, custody, observer) != "HOLD_PAIR_MATCH_ONLY":
            return held("HOLD_READY_PAIR")
        end = ports.confirm()
        if not _current(end, current, pins) or end.tick < start.tick:
            return held("HOLD_CUT_CHANGED")
        return held("HOLD_SYNTHETIC_READINESS_MATCH_ONLY")
    except Exception:
        # Unavailable or ambiguous readback: no further calls or replay.
        return held("HOLD_READ_PORT")
