"""Offline counterexample finder for the proposed *future-only* Q04 scope.

Synthetic, canonical projections only. No production format, OS probes, role calls,
or grant path. An unchanged result is NOT an authority/freshness guarantee.
Compare two observations against a separately retained synthetic review pin;
never create a R4b history reference or change the old disposition.
"""
from hashlib import sha256
import json

import preparation as p

SCHEMA = "Q04.SYNTHETIC.FUTURE-ONLY.R16"
# A bounded model, not additional frozen requirements. Each label names a
# distinct identity/effect set in the toy model, not an actual filename or SID.
DOMAINS = ("principal", "authority", "lease", "executor", "broker", "queue",
           "handle", "target", "custody", "ledger", "restore", "effect")
ACTIVITY = ("active_grants", "usable_leases", "runnable_jobs", "open_writers",
            "pending_io", "queued_or_external", "unconfined_effects")
PINS = ("legacy_packet", "lineage", "future_scope", "inventory", "fence",
        "current_head", "revocation", "witness", "clock", "challenge", "confirm")
NUMBERS = ("revoked_through", "first_new_epoch", "not_before", "expires")
VIEW = ("schema", "context", "challenge", "tick", "old", "future", "transit",
        "edges", "legacy_activity", "min_epochs")


def _require(ok):
    if not ok:
        raise ValueError("invalid synthetic projection")


def _read(raw):
    _require(type(raw) is bytes and 0 < len(raw) <= p.SIZE)
    obj = json.loads(raw.decode("ascii"), object_pairs_hook=p.duplicate_free)
    _require(p.identity(obj) == sha256(raw).hexdigest())
    return obj


def _uint(n):
    return type(n) is int and 0 <= n < 2**64


def _closure(graph, roots):
    seen = set(roots)
    stack = list(seen)
    while stack:
        for dst in graph[stack.pop()]:
            if dst not in seen:
                seen.add(dst)
                stack.append(dst)
    return seen


def _reason(v, pin):
    # Include retained legacy objects and future write/effect identities
    # themselves, not only actors. E.g. a shared external sink can duplicate
    # a business effect without either executor touching the other's file.
    for lane in ("old", "future"):
        _require(p.exact(v[lane], DOMAINS))
    _require(type(v["transit"]) is list and len(v["transit"]) <= 32)
    old, new = list(v["old"].values()), list(v["future"].values())
    nodes = old + new + v["transit"]
    _require(all(p.pin(i) for i in nodes))
    if len(set(nodes)) != len(nodes):
        return "IDENTITY_ALIAS"
    _require(type(v["edges"]) is list and len(v["edges"]) <= 72)
    graph = {i: set() for i in nodes}
    for pair in v["edges"]:
        _require(type(pair) is list and len(pair) == 2)
        a, b = pair
        _require(a in graph and b in graph and b not in graph[a])
        graph[a].add(b)
    left, right = _closure(graph, old), _closure(graph, new)
    if left & right:
        return "SHARED_REACHABLE_EFFECT"
    # A common upstream deputy is also unsafe even when no downstream
    # intersection would be reached from either declared root alone.
    for node in v["transit"]:
        reached = _closure(graph, [node])
        if reached & left and reached & right:
            return "SHARED_DEPUTY"
    if len(left | right) != len(nodes):
        return "UNCLASSIFIED_RESOURCE"
    activity = v["legacy_activity"]
    _require(p.exact(activity, ACTIVITY) and all(_uint(x) for x in activity.values()))
    if any(activity.values()):
        return "LIVE_OR_UNCONTAINED"
    floors = v["min_epochs"]
    _require(p.exact(floors, nodes) and all(_uint(x) for x in floors.values()))
    if any(n != pin["first_new_epoch"] for n in floors.values()):
        return "FENCE_GAP"
    # Pin graph and resource inventory separately from observation timing.
    if p.identity({k:v[k] for k in ("old", "future", "transit", "edges")}) != pin["inventory"]:
        return "INVENTORY_DRIFT"
    return None


def inspect_future(legacy, review, before, after, *, expected_review, now):
    """Synthetic counterexample screen. All outputs are HOLD, including match.

    Inputs are canonical ASCII JSON bytes except detached digest and clock tick.
    Assumes a complete externally bounded influence graph, normalized aliases,
    old epochs <= revoked_through, and independently measured enforcement floors.
    No input here can establish those assumptions or prevent changes after read.
    """
    def held(reason):
        return p.deny("HOLD_" + reason, history="UNKNOWN", history_resolved=False,
                      authority=False, dispatch=False, registered=False,
                      accepted=False, future_qualified=False)
    try:
        _require(p.pin(expected_review) and _uint(now))
        legacy_obj = _read(legacy)
        if (p.inspect(legacy)["reason"] != "HOLD_ORIGINAL_READBACK_ONLY"
                or legacy_obj["history"] != dict(state="UNKNOWN", attempt_ref=None, readbacks=None)):
            return held("NOT_UNKNOWN_PROFILE")
        for group, keys in (("reviews", p.REVIEWS), ("enrollment", p.STAGE), ("providers", p.PORTS)):
            _require(legacy_obj[group] == dict.fromkeys(keys))
        pin = _read(review)
        _require(p.exact(pin, ("schema",) + PINS + NUMBERS) and pin["schema"] == SCHEMA)
        _require(all(p.pin(pin[k]) for k in PINS) and len({pin[k] for k in PINS}) == len(PINS))
        _require(all(_uint(pin[k]) for k in NUMBERS))
        if (p.identity(pin) != expected_review or pin["legacy_packet"] != p.identity(legacy_obj)
                or pin["future_scope"] in (p.identity(legacy_obj["scope"]), legacy_obj["scope"]["scope_ref"])):
            return held("SCOPE_OR_REVIEW")
        if pin["revoked_through"] >= pin["first_new_epoch"]:
            return held("EPOCH_OVERLAP")
        prior = None
        for raw, key in ((before, "challenge"), (after, "confirm")):
            v = _read(raw)
            _require(p.exact(v, VIEW) and v["schema"] == SCHEMA and _uint(v["tick"]))
            if v["context"] != expected_review or v["challenge"] != pin[key]:
                return held("CROSS_CUT_OR_CHALLENGE")
            if not (pin["not_before"] <= v["tick"] <= now < pin["expires"]
                    and (prior is None or prior < v["tick"])):
                return held("STALE_OR_UNORDERED")
            reason = _reason(v, pin)
            if reason:
                return held(reason)
            prior = v["tick"]
        return held("SYNTHETIC_DISJOINT_MODEL_ONLY")
    except (ValueError, TypeError, KeyError, RecursionError, UnicodeError, OverflowError):
        return held("INVALID_OR_INCOMPLETE")
