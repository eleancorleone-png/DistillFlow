"""Bounded offline evidence frontier. Inputs are assertions, not authority."""
import itertools
import json
import sys

LIMIT = 262144
STATES = {"PASS", "FAIL", "UNKNOWN"}

def need(ok):
    if not ok:
        raise ValueError("MALFORMED_INPUT")

def obj(row, *keys):
    need(type(row) is dict and set(row) == set(keys))

def text(x):
    need(type(x) is str and 0 < len(x) <= 1024 and x == x.strip())

def strings(x):
    need(type(x) is list and len(x) <= 96)
    for key in x:
        text(key)
    need(len(set(x)) == len(x))

def pairs(items):
    out = {}
    for k, v in items:
        need(k not in out)
        out[k] = v
    return out

def parse(source):
    need(len(source) <= LIMIT)
    return json.loads(source, object_pairs_hook=pairs,
                      parse_constant=lambda _: need(False))

def evaluate(data):
    obj(data, "facts", "goals", "candidates")
    facts, goals, routes = (data[k] for k in ("facts", "goals", "candidates"))
    need(type(facts) is dict and 0 < len(facts) <= 96)
    need(type(goals) is dict and 0 < len(goals) <= 12)
    need(type(routes) is list and len(routes) <= 12)
    for name, fact in facts.items():
        text(name)
        obj(fact, "state", "evidence", "scope")
        text(fact["state"])
        text(fact["scope"])
        strings(fact["evidence"])
        need(fact["state"] in STATES)
        need(fact["state"] == "UNKNOWN" or bool(fact["evidence"]))
    def refs(keys):
        strings(keys)
        need(all(key in facts for key in keys))
    for name, goal in goals.items():
        text(name)
        obj(goal, "required", "scopes")
        refs(goal["required"])
        need(bool(goal["required"]))
        obj(goal["scopes"], *goal["required"])
        for scope in goal["scopes"].values():
            text(scope)
    ids = set()
    for route in routes:
        obj(route, "id", "goal", "required", "produced", "scope", "cost", "risk", "historical")
        for field in ("id", "goal", "scope"):
            text(route[field])
        need(route["id"] not in ids and route["goal"] in goals)
        ids.add(route["id"])
        refs(route["required"])
        refs(route["produced"])
        need(type(route["historical"]) is bool)
        need(all(type(route[k]) is int and 0 <= route[k] <= 999 for k in ("cost", "risk")))
    def blockers(keys, scope=None):
        answer = []
        for key in sorted(keys):
            row = facts[key]
            reason = "SCOPE_MISMATCH" if scope is not None and row["scope"] != (scope[key] if type(scope) is dict else scope) else row["state"]
            if reason != "PASS":
                answer.append({"fact":key, "reason":reason, "evidence":row["evidence"]})
        return answer
    candidates, options, review_queue = {}, [], []
    for route in sorted(routes, key=lambda x:x["id"]):
        bid = route["id"]
        blocked = blockers(route["required"],route["scope"])
        reasons = {row["reason"] for row in blocked}
        scope_bad = (not route["historical"] and not route["produced"]) or any(
            facts[k]["scope"] != route["scope"] or
            goals[route["goal"]]["scopes"].get(k) != route["scope"] for k in route["produced"])
        state = ("HISTORICAL" if route["historical"] else "CONTRADICTED" if "FAIL" in reasons
                 else "HOLD" if blocked or scope_bad else "PASS_TO_REVIEW")
        candidates[bid] = {"state":state,"blockers":blocked,"output_scope_mismatch":scope_bad}
        if state == "PASS_TO_REVIEW":
            review_queue.append((route["risk"],route["cost"],bid))
        if not route["historical"] and not scope_bad and not reasons-{"UNKNOWN"}:
            options.append((route["scope"],set(route["produced"]),{row["fact"] for row in blocked}))
    goals_out = {}
    for name, goal in sorted(goals.items()):
        bad = blockers(goal["required"],goal["scopes"])
        unknown = {row["fact"] for row in bad if row["reason"] in ("UNKNOWN","SCOPE_MISMATCH")}
        failed = any(row["reason"]=="FAIL" for row in bad)
        observed = "FAIL" if failed else "UNKNOWN" if unknown else "PASS"
        sets = {frozenset()} if observed == "PASS" else set()
        if observed == "UNKNOWN":
            paths = [({k for k in out & unknown if goal["scopes"][k] == scope},gates)
                     for scope,out,gates in options]
            paths = [(out,gates) for out,gates in paths if out]
            for count in range(1,len(paths)+1):
                for group in itertools.combinations(paths,count):
                    if set.union(*(covered for covered,_ in group)) == unknown:
                        sets.add(frozenset(unknown.union(*(needed for _,needed in group))))
        smallest = [x for x in sets if not any(y < x for y in sets)]
        goals_out[name] = {"state":observed,"blockers":bad,
                           "minimal_missing_evidence_sets":sorted(map(sorted,smallest),key=lambda x:(len(x),x))}
    return {"execution_authorized":False,"goals":goals_out,"candidates":candidates,
            "review_queue":[bid for _,_,bid in sorted(review_queue)],
            "frontier_scope":"FINITE_LIST_ONLY"}

if __name__ == "__main__":
    try:
        print(json.dumps(evaluate(parse(sys.stdin.buffer.read(LIMIT+1))),
                         sort_keys=True, separators=(",",":")))
    except (ValueError,RecursionError):
        print("MALFORMED_INPUT",file=sys.stderr)
        sys.exit(2)
