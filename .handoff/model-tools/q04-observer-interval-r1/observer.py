"""Synthetic read-window comparison only. No real observations or authorization.
Input: bounded JSON bytes, caller must supply EOF. Exit 79 even for a match.
"""
import json
import sys

LIMIT = 16384
ROLES = ("reader", "executor")
MUTATIONS = ("original_write", "original_append", "original_delete",
             "parent_delete_child", "parent_create_file")
HEADER = {"schema":"q04_h1_synthetic_interval_v1", "attempt":"synthetic:a1",
          "generation":"synthetic:g1", "scope":"Q04/NC05/H1"}
BIND = {"reader":"synthetic:w", "executor":"synthetic:e",
        "custodian":"synthetic:k", "source":"synthetic:independent_witness",
        "object":"synthetic:held_U1", "parent":"synthetic:protected_parent",
        "lease":"synthetic:lease_01", "read_token":"synthetic:token_w",
        "executor_token":"synthetic:token_e", "seal":"synthetic:seal_01"}
CONTINUITY = ("same_hold", "exclusive_cursor", "writers_closed",
              "sealed", "no_reopen", "role_lifetime", "window_current")


def expected():
    # Fixed non-secret diagnostic references, not claims of verified origin.
    trace = []
    for stage in ("before","interval","after"):
        row = dict(stage=stage, **HEADER, **BIND)
        if stage == "interval":
            row["checks"] = {k:True for k in CONTINUITY}
        else:
            checks = {"reader.original_read":[True,True]}
            for role in ROLES:
                for right in MUTATIONS:
                    checks[role+"."+right] = [True,False]
            row["checks"] = checks  # [API completed, access allowed]
        trace.append(row)
    return trace


def unique(pairs):
    d = dict(pairs)
    if len(d) != len(pairs):
        raise ValueError("duplicate")
    return d


def compare(raw):
    def hold(reason):
        return dict(reason=reason, status="HOLD_UNKNOWN", authorized=False,
                    retry=False, dispatch=False, qualified=False,
                    native_calls=0, actual_readback=False)
    if type(raw) is not bytes or not 0 < len(raw) <= LIMIT:
        return hold("size_or_type")
    try:
        rows = json.loads(raw.decode("utf-8"),object_pairs_hook=unique)
    except (ValueError,RecursionError):
        return hold("malformed_or_duplicate")
    if type(rows) is not list or len(rows)!=3:
        return hold("missing_window")
    for actual, wanted in zip(rows, expected()):
        if type(actual) is not dict or actual.keys()!=wanted.keys():
            return hold("row_shape")
        if any(actual[k]!=wanted[k] for k in wanted if k!="checks"):
            return hold("binding_or_order")
        got, need = actual["checks"], wanted["checks"]
        if type(got) is not dict or got.keys()!=need.keys():
            return hold("checks_shape")
        if wanted["stage"]=="interval":
            if any(v is not True for v in got.values()):
                return hold("continuity_unknown")
        else:
            for k, pair in need.items():
                v=got[k]
                if type(v) is not list or len(v)!=2 or any(type(x) is not bool for x in v):
                    return hold("decision_shape")
                if not v[0]:
                    return hold("api_failed")
                if v!=pair:
                    return hold("read_denied" if pair[1] else "mutation_allowed")
    return hold("fixed_synthetic_interval_match_only")


if __name__=="__main__":
    print(json.dumps(compare(sys.stdin.buffer.read(LIMIT+1)),sort_keys=True))
    sys.exit(79)
