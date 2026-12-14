"""Run python -B -m unittest -v test_k_projection with the adjacent frozen R4b pair."""
import hashlib
import json
import unittest
import k_projection as k
from test_preparation import fixture, r
import preparation as p


def blob(obj):
    return json.dumps(obj, separators=(",", ":"), sort_keys=True).encode("ascii")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sample():
    parent = fixture()
    ref = {name:r("synthetic:"+name) for name in k.KEYS}
    plan = dict(schema=k.SCHEMA, preparation=parent, refs=ref, pid=9, created=30, deadline=19,
                expected_sha256=sha(b"E0123456789abcdef0123456789abcdef"))
    plan_hash = sha(blob(plan))
    observer = parent["enrollment"][p.STAGE[3]]["reference"]
    claim, origin, tx = [parent["providers"][name]["reference"] for name in p.PORTS[:3]]
    terminal = dict(pid=9, created=30, exited=40, signaled=True, exit_code=0)
    seal = dict(object=ref["object"], digest=plan["expected_sha256"])
    values = [
        ("ENTRY", origin, plan_hash),
        ("BEFORE", observer, terminal),
        ("K_SPENT", claim, r("claim")),
        ("TRANSPORT_SPENT", tx, r("transport")),
        ("RAW_EOF", tx, dict(stream=ref["stream"], cap=34, count=33, eof=True,
                             frame="E0123456789abcdef0123456789abcdef", kernel=ref["kernel_terminal"])),
        ("AFTER_SAMPLE", observer, terminal.copy()),
        ("AFTER", origin, plan_hash),
        ("SEALED", observer, seal),
        ("READBACK", ref["readback_owner"], seal.copy())]
    trace = [dict(cut=c, source=s, value=v, tick=i) for i,(c,s,v) in enumerate(values, 10)]
    return plan, trace


def chain(plan, trace):
    prev = sha(blob(plan))
    for row in trace:
        row["prev"] = prev
        prev = p.identity(row)
    return blob(trace)


class Projection(unittest.TestCase):
    def check(self, pb, pin, raw, reason):
        out = k.inspect(pb, pin, raw)
        self.assertEqual(out["reason"], reason)
        self.assertEqual(out["decision"], "HOLD")
        self.assertEqual(out["live_verified"], 0)
        self.assertFalse(any(v for name,v in out.items() if name.startswith("permits_") or name=="retry"))
        self.assertNotIn(k.FRAME, blob(out))

    def test_fixed_projection_not_a_grant(self):
        plan,t = sample()
        self.check(blob(plan),sha(blob(plan)),chain(plan,t),"HOLD_K_FIXTURE_CONSISTENT")

    def test_detached_pin(self):
        plan,t = sample()
        self.check(blob(plan),r("other"),chain(plan,t),"HOLD_PLAN_PIN")

    def test_registration(self):
        for slot in p.PORTS[:3]:
            plan,t = sample()
            plan["preparation"]["providers"][slot] = None
            self.check(blob(plan),sha(blob(plan)),chain(plan,t),"HOLD_PREPARATION")

    def test_prior(self):
        plan,t = sample()
        plan["refs"]["attempt"] = plan["preparation"]["history"]["attempt_ref"]
        self.check(blob(plan),sha(blob(plan)),chain(plan,t),"HOLD_ALIAS_OR_REUSED_ATTEMPT")

    def test_rechained_mismatch(self):
        for i,key,new in [(5,"pid",8),(5,"exited",41),(1,"signaled",1),(1,"exit_code",False),
                          (4,"eof",1),(4,"kernel",r("other")),(4,"stream",r("other")),
                          (4,"count",32),(4,"cap",33),(4,"frame","E"+"f"*32),
                          (4,"frame","E"+"F"*32),(7,"digest",r("other")),(8,"object",r("other"))]:
            with self.subTest(i=i,key=key,new=new):
                plan,t = sample()
                t[i]["value"][key] = new
                self.check(blob(plan),sha(blob(plan)),chain(plan,t),"HOLD_VALUE")

    def test_claim_role(self):
        plan,t = sample()
        t[3]["value"] = t[2]["value"]
        self.check(blob(plan),sha(blob(plan)),chain(plan,t),"HOLD_VALUE")

    def test_source_and_order(self):
        plan,t = sample()
        t[2],t[3] = t[3],t[2]
        self.check(blob(plan),sha(blob(plan)),chain(plan,t),"HOLD_CHAIN")
        plan,t = sample()
        t[8]["source"] = t[7]["source"]
        self.check(blob(plan),sha(blob(plan)),chain(plan,t),"HOLD_CHAIN")

    def test_timeout(self):
        for tick in [1,True,19,20]:
            plan,t = sample()
            t[7]["tick"] = tick
            self.check(blob(plan),sha(blob(plan)),chain(plan,t),"HOLD_TIME")

    def test_incomplete_and_changed_chain(self):
        plan,t = sample()
        self.check(blob(plan),sha(blob(plan)),chain(plan,t[:-1]),"HOLD_INCOMPLETE")
        chain(plan,t)
        t[5]["prev"] = r("other")
        self.check(blob(plan),sha(blob(plan)),blob(t),"HOLD_CHAIN")

    def test_duplicate(self):
        plan,t = sample()
        self.check(blob(plan),sha(blob(plan)),b'{"x":0,"x":0}',"HOLD_INPUT")

