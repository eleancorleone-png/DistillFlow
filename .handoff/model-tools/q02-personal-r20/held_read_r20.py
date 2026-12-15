"""Isolated Q02 witness: two descriptor snapshots on one retained read handle."""
from dataclasses import asdict
from pathlib import Path
from held_acl_r20 import Sample, compare_held_boundary
from personal_read_r19 import (HEX, MARKER, NativeRead, Plan, RECORD_LIMIT, MAX_AGE_NS,
                               append_once, digest, gate_time, need, read_record,
                               scoped_directory, wire)

PROFILE = "Q02.PERSONAL.APP-READ.0.2-DRAFT"

def result(state, **facts):
    return dict(status=state, profile=PROFILE, synthetic=True, accepted=False,
                authority=False, dispatch_production=False, etw_started=False, retry=False, **facts)

def intent(plan, pin):
    need(type(plan) is Plan and type(pin) is Sample, "PIN_TYPE")
    plan.check()
    need(pin.object_id == plan.object_id and type(pin.descriptor_sha256) is str
         and bool(HEX.fullmatch(pin.descriptor_sha256)) and int(pin.descriptor_sha256, 16),
         "HELD_PIN")
    obj = dict(profile=PROFILE, plan=asdict(plan), protection=pin.descriptor_sha256)
    need(len(wire(obj)) <= RECORD_LIMIT, "INTENT_RECORD_BOUND")
    return obj

def fields(plan, prior, count, claimed):
    return dict(intent_sha256=digest(wire(prior)), object_id=plan.object_id,
                protection=prior["protection"], offset=plan.offset, requested=plan.requested,
                returned=count, bytes_sha256=claimed)

def run_held(workspace, plan, pin):
    """Trusted ordinary fixture root only; pin preview does not retain the initial open."""
    try:
        prior = intent(plan, pin)
        started = gate_time(plan, 0)
        root = scoped_directory(Path(workspace))
        box = root / plan.nonce
    except (OSError, TypeError, ValueError):
        return result("HOLD_BEFORE_INTENT")
    try:
        box.mkdir(exist_ok=False)
    except OSError:
        return result("HOLD_EXISTS_OR_INACCESSIBLE")
    try:
        append_once(box / "intent.json", prior)
        with NativeRead(root / MARKER) as src:
            need(compare_held_boundary(src.h, pin) == pin, "PRE_PROTECTION")
            before = gate_time(plan, started)
            data = src.one_read(plan.offset, plan.requested)
            need(compare_held_boundary(src.h, pin) == pin, "POST_PROTECTION")
            after = gate_time(plan, before)
        closed = gate_time(plan, after)
        claim = fields(plan, prior, len(data), digest(data))
        append_once(box / "terminal.json", dict(claim, before_ns=before, after_ns=after, closed_ns=closed))
        return result("HELD_BOUNDARY_CANDIDATE_ONLY", **claim)
    except (OSError, TypeError, ValueError):
        return result("HOLD_RECONCILE_ONLY")

def inspect_held(workspace, plan, pin, expected_returned, expected_digest):
    """Read bounded local evidence after owner exit; does not assert independent authority."""
    try:
        prior = intent(plan, pin)
        need(type(expected_returned) is int and 0 <= expected_returned <= plan.requested and
             type(expected_digest) is str and bool(HEX.fullmatch(expected_digest)), "EXPECTATION")
        box = scoped_directory(scoped_directory(Path(workspace)) / plan.nonce)
        need(wire(read_record(box / "intent.json")) == wire(prior), "INTENT_MISMATCH")
        claim = fields(plan, prior, expected_returned, expected_digest)
        t = read_record(box / "terminal.json")
        names = ("before_ns", "after_ns", "closed_ns")
        need(set(t) == set(claim) | set(names) and all(type(t[k]) is type(v) and t[k] == v
                                                     for k, v in claim.items()), "TERMINAL_MISMATCH")
        a, b, c = (t[k] for k in names)
        need(all(type(x) is int for x in (a, b, c)) and 0 < a <= b <= c < plan.until_ns and
             plan.until_ns - a <= MAX_AGE_NS, "WINDOW")
        return result("MATCHED_HELD_DRAFT_ONLY", **claim)
    except (OSError, TypeError, ValueError):
        return result("HOLD_UNVERIFIED_TERMINAL")
