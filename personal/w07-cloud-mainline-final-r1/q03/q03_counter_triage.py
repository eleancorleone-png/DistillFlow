"""W07 Q03 read-only diagnostic: a projected counter delta is not proof.
No ETW, helper process, path input, authorization, replay, or acceptance.
Input on stdin: one q03.counter-triage.v1 JSON projection, <=8192 bytes.
"""
import json
import re
import sys

COUNTERS = ("EventsLost", "LogBuffersLost", "RealTimeBuffersLost")
OWN = {"FILE": "LogBuffersLost", "RT": "RealTimeBuffersLost"}
CTX = ("lane", "profile", "attempt", "host", "boot", "session", "generation")
ROW = ("scope", "phase", "status", "sequence", "mode", "offset", "target", "counters")
DIGEST = re.compile(r"(?!0{64})[0-9a-f]{64}")
REQUIRED = {"FILE": "same-held ETL through STOP, sealed header and independent readback",
            "RT": "authenticated callback/witness streams, same-generation STOP and natural drain"}

def exact(d, keys):
    return type(d) is dict and set(d) == set(keys)

def u32(n):
    return type(n) is int and 0 <= n <= 0xffffffff

def finish(reason, lane=None, signal=None, delta=None):
    return dict(schema="q03.counter-triage.result.v1", lane=lane, reason=reason,
                counter=OWN.get(lane), reported_counter_signal=signal, reported_delta=delta,
                projection_only=True, required_native_evidence=REQUIRED.get(lane),
                independent_observation_verified=False, positive_loss_verified=False,
                qualified=False, authorize=False, start_etw=False, retry=False, decision="HOLD")

def classify(v):
    if not exact(v, ("schema", "scope", "query", "stop", "stop_calls", "exclusive_slot", "corroboration")):
        return finish("MALFORMED_PROJECTION")
    p = v["scope"]
    if not exact(p, CTX) or type(p["lane"]) is not str or p["lane"] not in OWN:
        return finish("SCOPE_INVALID")
    lane = p["lane"]
    profile = "PRIVATE_E3" if lane == "FILE" else "REAL_TIME_EVENT_RECORD"
    if v["schema"] != "q03.counter-triage.v1" or p["profile"] != profile or not all(
        type(p[k]) is str and DIGEST.fullmatch(p[k]) for k in CTX[2:]
    ):
        return finish("SCOPE_INVALID", lane)
    if v["exclusive_slot"] is not True:
        return finish("EXCLUSIVE_SLOT_NOT_CORROBORATED", lane)
    if type(v["stop_calls"]) is not int or v["stop_calls"] != 1:
        return finish("STOP_COUNT_UNKNOWN", lane)
    a, b = v["query"], v["stop"]
    for row, phase in ((a, "QUERY"), (b, "STOP")):
        if not exact(row, ROW) or row["scope"] != p or row["phase"] != phase:
            return finish("OBSERVATION_FAILED_BINDING", lane)
        if not u32(row["status"]) or row["status"] != 0:
            return finish("OBSERVATION_FAILED_CONTROL_STATUS", lane)
        if not u32(row["sequence"]) or not u32(row["mode"]) or not u32(row["offset"]):
            return finish("OBSERVATION_FAILED_RAW_METADATA", lane)
        c = row["counters"]
        if not exact(c, COUNTERS) or not all(u32(c[k]) for k in COUNTERS):
            return finish("OBSERVATION_FAILED_COUNTER", lane)
    x, y = a["counters"], b["counters"]
    if a["sequence"] >= b["sequence"]:
        return finish("OBSERVATION_FAILED_WINDOW", lane)
    if any(y[k] < x[k] for k in COUNTERS):
        return finish("OBSERVATION_FAILED_COUNTER_DECREASE_OR_WRAP", lane)
    k = OWN[lane]
    delta = y[k] - x[k]
    signal = "REPORTED_POSITIVE_DELTA" if delta else "REPORTED_ZERO_DELTA"
    other = OWN["RT" if lane == "FILE" else "FILE"]
    # Never infer interval coverage or no lost events from a zero buffer delta.
    mismatch = any(r["mode"] != (0x20801 if lane == "FILE" else 0x100)
                   or (lane == "FILE" and (r["offset"] == 0 or r["target"] != "configured_only"))
                   or (lane == "RT" and (r["offset"] != 0 or r["target"] is not None))
                   for r in (a, b))
    if mismatch or x[other] or y[other]:
        return finish("OBSERVATION_FAILED_RAW_ROUTE", lane, signal, delta)
    c = v["corroboration"]
    if c is None:
        return finish("OBSERVATION_FAILED_CORROBORATION_MISSING", lane, signal, delta)
    k_role = "SEALED_ETL_HEADER" if lane == "FILE" else "DRAINED_CALLBACK_READBACK"
    if not exact(c, ("scope", "kind", "stop_sequence", "counter", "stop_value", "raw_digest")) or c["scope"] != p:
        return finish("OBSERVATION_FAILED_CORROBORATION_BINDING", lane, signal, delta)
    if not (c["kind"] == k_role and c["counter"] == k and
            type(c["raw_digest"]) is str and DIGEST.fullmatch(c["raw_digest"]) and
            u32(c["stop_sequence"]) and c["stop_sequence"] == b["sequence"] and
            u32(c["stop_value"]) and c["stop_value"] == y[k]):
        return finish("OBSERVATION_FAILED_CORROBORATION_CONFLICT", lane, signal, delta)
    return finish("POSITIVE_DELTA_PROJECTION_ONLY" if delta else "ZERO_DELTA_PROJECTION_ONLY",
                  lane, signal, delta)

def loads(s):
    def pairs(xs):
        d = dict(xs)
        if len(d) != len(xs):
            raise ValueError("duplicate")
        return d
    def constant(_):
        raise ValueError("constant")
    return json.loads(s.decode("utf-8"), object_pairs_hook=pairs, parse_constant=constant)

def main():
    try:
        raw = sys.stdin.buffer.read(8193)
        if len(raw) > 8192:
            raise ValueError("size")
        report = classify(loads(raw))
    except (ValueError, RecursionError, OSError):
        report = finish("MALFORMED_PROJECTION")
    print(json.dumps(report, sort_keys=True, separators=(",", ":")))
    return 2 if report["reason"].startswith(("MALFORMED", "SCOPE", "OBSERVATION_FAILED", "STOP_COUNT", "EXCLUSIVE")) else 0

if __name__ == "__main__":
    sys.exit(main())
