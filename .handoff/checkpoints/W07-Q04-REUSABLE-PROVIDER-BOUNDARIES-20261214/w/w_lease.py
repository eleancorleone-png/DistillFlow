"""Offline only: join synthetic W effect metadata to a post-run R4B packet.
No native provider, grant, actual object, I/O, trusted clock, authority or replay DB.
Requires sibling preparation.py at cb2100d8e0a177f48412ffc82f959f9436178100
(.handoff/checkpoints/W07-Q04-FIRST-REGISTRATION-GAPS-R4B-20261214).
B2 release_inventory.py at a34433175d88e36a6beffa329786fb4d271d53d7,
PLAN['real-w-lease.obj']; read33_held_effect_r2.c at eda58c7040366a3bbb8887db9a3597102526121c.
"""
import json
import preparation as p

W_SHA = "55597278c444341797adc1761cf0d4f30d605fd41326ff857e5a1958fb83bdc6"
STEPS = ("acquire", "effect", "confirm")
PORT = dict(zip(STEPS, (p.PORTS[3], p.PORTS[5], p.PORTS[4])))
IDS = ("attempt", "observer", "source", "authorization", "cursor_ref", "expected_sha256")
LIMIT = 24576


def tick(v):
    return type(v) is int and 0 < v < (1 << 64)


def inspect_w(raw):
    """Check internal consistency, not truth. Every outcome is HOLD/no retry."""
    try:
        if type(raw) is not bytes or not 0 < len(raw) <= LIMIT:
            return p.deny("HOLD_W_INPUT")
        x = json.loads(raw.decode("ascii"), object_pairs_hook=p.duplicate_free)
        if not p.exact(x, ("schema", "origin", "effect_sha256", "preparation", "lease", "trace")) or (
                x["schema"], x["origin"], x["effect_sha256"]) != (
                    "Q04.W.LEASE.TRACE.1", "synthetic_only", W_SHA):
            return p.deny("HOLD_W_INPUT")
        q = x["preparation"]
        check = p.inspect(json.dumps(q, separators=(",", ":")).encode("ascii"))
        if check != p.deny("HOLD_SYNTHETIC_STRUCTURE_ONLY", missing=[]):
            return p.deny("HOLD_W_PREPARATION")
        h, lease = q["history"], x["lease"]
        if h["state"] != "TERMINAL_REFERENCE_ONLY":
            return p.deny("HOLD_W_HISTORY")
        if not p.exact(lease, IDS + ("object_ref", "exclusive_until_tick")) or not all(
                p.pin(lease[k]) for k in IDS + ("object_ref",)) or not tick(lease["exclusive_until_tick"]):
            return p.deny("HOLD_W_LEASE")
        # object_ref is an opaque commitment to volume + file ID + unnamed stream.
        if lease["attempt"] != h["attempt_ref"] or lease["observer"] != q["enrollment"][
                "observer_principal_and_sink_owner"]["reference"]:
            return p.deny("HOLD_W_IDENTITY")
        if len(set(lease[k] for k in IDS + ("object_ref",))) != len(IDS) + 1:
            return p.deny("HOLD_W_ALIAS")
        trace = x["trace"]
        if type(trace) is not list or len(trace) != 3:
            return p.deny("HOLD_W_RECONCILE_ONLY")
        context = p.identity(dict(preparation=q, lease=lease, effect_sha256=W_SHA))
        previous = 0
        for step, item in zip(STEPS, trace):
            expected = dict(step=step, lease_binding=context,
                            provider_ref=q["providers"][PORT[step]]["reference"],
                            object_ref=lease["object_ref"], cursor_ref=lease["cursor_ref"],
                            offset=33 if step == "confirm" else 0, revoked=False,
                            revocation_ref=h["readbacks"]["revocation_head"]["reference"])
            if step == "effect":
                expected.update(outcome="COMPLETE", consume_count=1, got=33,
                                digest=lease["expected_sha256"])
            if not p.exact(item, tuple(expected) + ("tick",)):
                return p.deny("HOLD_W_RECONCILE_ONLY")
            if not tick(item["tick"]) or not previous <= item["tick"] < lease["exclusive_until_tick"]:
                return p.deny("HOLD_W_CLOCK")
            previous = item["tick"]
            if any(type(item[k]) is not type(v) or item[k] != v for k, v in expected.items()):
                return p.deny("HOLD_W_RECONCILE_ONLY")
        return p.deny("HOLD_W_SYNTHETIC_TRACE_ONLY")
    except (ValueError, TypeError, RecursionError, KeyError, OverflowError):
        return p.deny("HOLD_W_INPUT")
