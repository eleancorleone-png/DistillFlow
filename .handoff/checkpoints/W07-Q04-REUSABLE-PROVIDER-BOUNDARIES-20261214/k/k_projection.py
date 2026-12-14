"""Q04 K: compare offline projections only; no native provider, I/O or grants.

R4b preparation.py + test_preparation.py at cb2100d8e0a177f48412ffc82f959f9436178100
.handoff/checkpoints/W07-Q04-FIRST-REGISTRATION-GAPS-R4B-20261214/
Native contract at a34433175d88e36a6beffa329786fb4d271d53d7
.handoff/model-tools/q04-personal-custody-capture-k-r1/q04_k_capture_one_r1.c
This additive schema is NOT a deployed wire format. All references are synthetic.
"""
import hashlib
import json
import re
import preparation as p

SCHEMA = "Q04.K.PROJECTION.R1"
KEYS = ("attempt", "object", "stream", "process", "event", "holder", "lease",
        "image", "reader", "writers_closed", "read_exclusive", "private_route",
        "bounded_io", "kernel_terminal", "readback_owner")
CUTS = ("ENTRY", "BEFORE", "K_SPENT", "TRANSPORT_SPENT", "RAW_EOF", "AFTER_SAMPLE",
        "AFTER", "SEALED", "READBACK")
FRAME = b"E0123456789abcdef0123456789abcdef"
MAX = 32768


def _parse(raw):
    if type(raw) is not bytes or not 0 < len(raw) <= MAX:
        raise ValueError
    return json.loads(raw.decode("ascii"), object_pairs_hook=p.duplicate_free)


def _uint(value, bits=64):
    return type(value) is int and 0 < value < (1 << bits)


def inspect(plan_bytes, plan_sha256, trace_bytes):
    """Separate plan hash is mandatory but has NO intrinsic trust or freshness.
    Only an exact fixture may be compared. Neither stores nor consumes anything.
    The trace is an ordered projection; never serialize real process data here.
    """
    hold = p.deny
    if not p.pin(plan_sha256) or type(plan_bytes) is not bytes or len(plan_bytes) > MAX:
        return hold("HOLD_PLAN")
    if hashlib.sha256(plan_bytes).hexdigest() != plan_sha256:
        return hold("HOLD_PLAN_PIN")
    try:
        plan = _parse(plan_bytes)
        if (not p.exact(plan, ("schema", "preparation", "refs", "pid", "created",
                               "deadline", "expected_sha256")) or plan["schema"] != SCHEMA):
            return hold("HOLD_PLAN_SCHEMA")
        prep = plan["preparation"]
        classified = p.inspect(json.dumps(prep, separators=(",", ":")).encode("ascii"))
        if classified["reason"] != "HOLD_SYNTHETIC_STRUCTURE_ONLY":
            return hold("HOLD_PREPARATION", parent_reason=classified["reason"])
        refs = plan["refs"]
        if not p.exact(refs, KEYS) or not all(map(p.pin, refs.values())):
            return hold("HOLD_REFS")
        history = prep["history"]
        evidence = {item["reference"] for group in (prep["reviews"], prep["enrollment"],
                    prep["providers"], history["readbacks"]) for item in group.values()}
        pins = set(refs.values())
        if (len(pins) != len(KEYS) or pins.intersection(evidence)
                or pins.intersection(prep["scope"].values()) or history["attempt_ref"] in pins):
            return hold("HOLD_ALIAS_OR_REUSED_ATTEMPT")
        if not (_uint(plan["pid"], 32) and _uint(plan["created"]) and _uint(plan["deadline"])):
            return hold("HOLD_PROCESS_PIN")
        expected = plan["expected_sha256"]
        if expected != hashlib.sha256(FRAME).hexdigest():
            return hold("HOLD_NOT_FIXED_FIXTURE")
        rows = _parse(trace_bytes)
        if type(rows) is not list or len(rows) != len(CUTS):
            return hold("HOLD_INCOMPLETE")
        slots = [prep["providers"][s]["reference"] for s in p.PORTS[:3]]
        owner = prep["enrollment"][p.STAGE[3]]["reference"]
        sources = (slots[1], owner, slots[0], slots[2], slots[2], owner, slots[1],
                   owner, refs["readback_owner"])
        prev = plan_sha256
        last = 0
        for cut, src, row in zip(CUTS, sources, rows):
            if (not p.exact(row, ("cut", "source", "prev", "tick", "value"))
                    or row["cut"] != cut or row["source"] != src or row["prev"] != prev):
                return hold("HOLD_CHAIN", cut=cut)
            tick = row["tick"]
            if not _uint(tick) or not last <= tick < plan["deadline"]:
                return hold("HOLD_TIME", cut=cut)
            last = tick
            v = row["value"]
            if cut in ("ENTRY", "AFTER"):
                ok = v == plan_sha256
            elif cut in ("BEFORE", "AFTER_SAMPLE"):
                ok = (p.exact(v, ("pid", "created", "exited", "signaled", "exit_code"))
                      and v["signaled"] is True and type(v["exit_code"]) is int
                      and v["exit_code"] == 0 and _uint(v["pid"], 32)
                      and v["pid"] == plan["pid"] and _uint(v["created"])
                      and v["created"] == plan["created"] and _uint(v["exited"])
                      and v["exited"] >= v["created"])
                if cut == "BEFORE":
                    before = v
                else:
                    ok = ok and v == before
            elif cut in ("K_SPENT", "TRANSPORT_SPENT"):
                ok = (p.pin(v) and v not in evidence | pins | set(prep["scope"].values())
                      and v not in (history["attempt_ref"], expected, plan_sha256))
                if cut == "K_SPENT":
                    claim = v
                else:
                    ok = ok and claim != v
            elif cut == "RAW_EOF":
                ok = (p.exact(v, ("stream", "cap", "count", "eof", "frame", "kernel"))
                      and v["stream"] == refs["stream"] and v["kernel"] == refs["kernel_terminal"]
                      and type(v["cap"]) is int and v["cap"] == 34 and type(v["count"]) is int
                      and v["count"] == 33 and v["eof"] is True and type(v["frame"]) is str
                      and re.fullmatch(r"E[0-9a-f]{32}", v["frame"])
                      and hashlib.sha256(v["frame"].encode("ascii")).hexdigest() == expected)
            elif cut in ("SEALED", "READBACK"):
                ok = v == {"object": refs["object"], "digest": expected}
            else:
                return hold("HOLD_UNKNOWN")
            if not ok:
                return hold("HOLD_VALUE", cut=cut)
            prev = p.identity(row)
        return hold("HOLD_K_FIXTURE_CONSISTENT", projection_sha256=prev)
    except (ValueError, TypeError, KeyError, RecursionError, UnicodeError):
        return hold("HOLD_INPUT")

