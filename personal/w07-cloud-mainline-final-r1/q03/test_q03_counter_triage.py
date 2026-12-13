"""Deterministic synthetic tests; never populate scope on archived jobs."""
import copy
import hashlib
import io
import json
import sys
import q03_counter_triage as triage

def fixture(lane):
    names = triage.CTX[2:]
    scope = {k: hashlib.sha256(("synthetic/" + k).encode()).hexdigest() for k in names}
    scope.update(lane=lane, profile="PRIVATE_E3" if lane == "FILE" else "REAL_TIME_EVENT_RECORD")
    k = triage.OWN[lane]
    values = dict.fromkeys(triage.COUNTERS, 0)
    q = dict(scope=dict(scope), phase="QUERY", status=0, sequence=1,
             mode=0x20801 if lane == "FILE" else 0x100, offset=2170 if lane == "FILE" else 0,
             target="configured_only" if lane == "FILE" else None, counters=values)
    s = dict(q, scope=dict(scope), phase="STOP", sequence=3, counters=dict(values))
    c = dict(scope=dict(scope), stop_sequence=3, counter=k, stop_value=0, raw_digest="a"*64,
             kind="SEALED_ETL_HEADER" if lane == "FILE" else "DRAINED_CALLBACK_READBACK")
    return dict(schema="q03.counter-triage.v1", scope=scope, query=q, stop=s,
                stop_calls=1, exclusive_slot=True, corroboration=c)

def test():
    n = 0
    for lane in triage.OWN:
        k = triage.OWN[lane]
        other = "RT" if lane == "FILE" else "FILE"
        def apply(want, mutate=lambda x: None, signal=None):
            nonlocal n
            t = fixture(lane)
            mutate(t)
            original = copy.deepcopy(t)
            r = triage.classify(t)
            assert r["reason"] == want, (want, r)
            assert r["reported_counter_signal"] == signal, r
            assert t == original
            assert r["decision"] == "HOLD"
            assert all(r[v] is False for v in ("authorize", "start_etw", "retry", "qualified",
                                                "independent_observation_verified", "positive_loss_verified"))
            n += 1
        def positive(v):
            v["stop"]["counters"][k] = v["corroboration"]["stop_value"] = 1
        zero = "REPORTED_ZERO_DELTA"
        pos = "REPORTED_POSITIVE_DELTA"
        apply("ZERO_DELTA_PROJECTION_ONLY", signal=zero)
        apply("ZERO_DELTA_PROJECTION_ONLY", lambda t: t["stop"]["counters"].update(EventsLost=9), zero)
        apply("POSITIVE_DELTA_PROJECTION_ONLY", positive, pos)
        apply("OBSERVATION_FAILED_CORROBORATION_MISSING", lambda t: (positive(t), t.update(corroboration=None)), pos)
        apply("OBSERVATION_FAILED_CORROBORATION_CONFLICT", lambda t: t["corroboration"].update(counter="EventsLost"), zero)
        apply("OBSERVATION_FAILED_CORROBORATION_CONFLICT", lambda t: t["corroboration"].update(stop_sequence=1), zero)
        apply("OBSERVATION_FAILED_CORROBORATION_CONFLICT", lambda t: t["corroboration"].update(stop_value=1), zero)
        apply("OBSERVATION_FAILED_CORROBORATION_BINDING", lambda t: t["corroboration"]["scope"].update(generation="b"*64), zero)
        apply("OBSERVATION_FAILED_BINDING", lambda t: t["stop"]["scope"].update(lane=other))
        apply("OBSERVATION_FAILED_CONTROL_STATUS", lambda t: t["stop"].update(status=234))
        apply("OBSERVATION_FAILED_WINDOW", lambda t: t["stop"].update(sequence=1))
        apply("OBSERVATION_FAILED_COUNTER_DECREASE_OR_WRAP", lambda t: t["query"]["counters"].update({k:0xffffffff}))
        apply("OBSERVATION_FAILED_COUNTER", lambda t: t["stop"]["counters"].update({k:0x100000000}))
        apply("OBSERVATION_FAILED_COUNTER", lambda t: t["stop"]["counters"].update({k:False}))
        apply("OBSERVATION_FAILED_RAW_ROUTE", lambda t: t["stop"]["counters"].update({triage.OWN[other]:1}), zero)
        apply("EXCLUSIVE_SLOT_NOT_CORROBORATED", lambda t: t.update(exclusive_slot=False))
        apply("STOP_COUNT_UNKNOWN", lambda t: t.update(stop_calls=2))
    drift = fixture("RT")
    for p in ("query", "stop"):
        drift[p].update(mode=0x400100, offset=2170, target="empty_slot")
    result = triage.classify(drift)
    assert result["reason"] == "OBSERVATION_FAILED_RAW_ROUTE"
    assert result["reported_counter_signal"] == "REPORTED_ZERO_DELTA" and not result["qualified"]
    n += 1
    for raw in (b'{"x":1,"x":2}', b'{"x":NaN}'):
        try:
            triage.loads(raw)
        except ValueError:
            n += 1
        else:
            raise AssertionError("strict decoder accepted malformed input")
    return {"checks":n, "scope":"offline_synthetic_projections", "new_etw_capture":False, "qualified":False}

if __name__ == "__main__":
    print(json.dumps(test(), sort_keys=True))
