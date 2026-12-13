"""Offline NC05 readiness delta: two private originals, not a launcher.

Trusted host supplies independent pins and two triples (expected AEM Binding,
observed AEM Binding from held reader, original bytes), in K.ready, W.arm
order. Never derive expected pins from those bytes. No CLI or file sink.
Fields below are a prospective wire contract, not a claim of enrollment.
source is the carrier pin used by pack_snapshot, NOT the /Zs header.
The four principal pins refer to canonical OS identities (not role labels or
session-specific token digests). enrollment pins their actual token evidence.
The clock pin binds one monotonic domain; deadline is exclusive. K holds a
protected slot; W must be armed BEFORE dispatch. Process/Job handles, later
membership, terminal cut and cleanup cannot be inferred from registration.
"""
import json
from nc05_release import FIXED, digest, require, unique
from nc05_observer_snapshot import PIN_FIELDS
from q04_private_original import Binding, verify

FIELDS = PIN_FIELDS + ("host_boot", "generation", "clock", "enrollment",
                       "issuer", "executor", "custodian", "observer", "slot", "lease")
SCHEMA = "q04.nc05.private-readiness.v1"
MAX = (1 << 63) - 1


def _read(triple, stage, pins, extra):
    require(type(triple) is tuple and len(triple) == 3)
    expected, observed, raw = triple
    require(type(expected) is Binding and type(observed) is Binding)
    require(type(raw) is bytes and 0 < len(raw) <= 4096)
    require(verify(expected, observed, raw)["status"] == "exact_unstaged")
    require(expected.task == FIXED["operation"] and expected.attempt == pins["attempt"])
    require(expected.stage == stage)
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    require(type(obj) is dict and set(obj) == {"schema", "stage", "pins", "tick"} | extra)
    require(obj["schema"] == SCHEMA and obj["stage"] == stage and obj["pins"] == pins)
    require(type(obj["tick"]) is int and 0 < obj["tick"] <= MAX)
    return obj


def inspect_readiness(expected_pins, clock_window, custody, observer):
    """clock_window = (not_before, trusted_current_tick, deadline).
    Match only. No issuance, role authentication, freshness proof or effect.
    """
    try:
        require(type(expected_pins) is tuple and len(expected_pins) == len(FIELDS))
        for value in expected_pins:
            digest(value)
        p = dict(zip(FIELDS, expected_pins))
        require(len({p[k] for k in ("issuer","executor","custodian","observer")}) == 4)
        require(type(clock_window) is tuple and len(clock_window) == 3)
        require(all(type(x) is int and 0 < x <= MAX for x in clock_window))
        start, now, end = clock_window
        k = _read(custody, "K.ready", p, {"mode"})
        require(k["mode"] == "protected_slot_held")
        w = _read(observer, "W.arm", p, {"mode", "custody_sha256"})
        require(w["mode"] == "read_only_prearmed")
        require(w["custody_sha256"] == custody[0].sha256)
        require(start <= k["tick"] < w["tick"] <= now < end)
    except (ValueError, RecursionError, TypeError, KeyError, OverflowError):
        return "HOLD_INPUT"
    return "HOLD_PAIR_MATCH_ONLY"
