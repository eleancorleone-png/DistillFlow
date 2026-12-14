import json
import unittest
import preparation as p
from test_preparation import fixture, r
import w_lease as w


def example():
    q = fixture()
    lease = dict(attempt=r("attempt"), observer=q["enrollment"][p.STAGE[3]]["reference"],
                 source=r("source"), authorization=r("authorization"), cursor_ref=r("cursor"),
                 object_ref=r("object"), expected_sha256=r("expected"), exclusive_until_tick=104)
    context = p.identity(dict(preparation=q, lease=lease, effect_sha256=w.W_SHA))
    trace = [dict(step=step, tick=t, provider_ref=q["providers"][p.PORTS[i]]["reference"],
                  lease_binding=context, object_ref=r("object"), cursor_ref=r("cursor"),
                  offset=at, revoked=False, revocation_ref=q["history"]["readbacks"]["revocation_head"]["reference"])
             for step, i, t, at in (("acquire",3,100,0), ("effect",5,101,0), ("confirm",4,103,33))]
    trace[1].update(outcome="COMPLETE", consume_count=1, got=33, digest=r("expected"))
    return dict(schema="Q04.W.LEASE.TRACE.1",origin="synthetic_only",effect_sha256=w.W_SHA,
                preparation=q,lease=lease,trace=trace)


class W(unittest.TestCase):
    def check(self, x, reason="HOLD_W_RECONCILE_ONLY"):
        raw = x if type(x) is bytes else json.dumps(x).encode()
        self.assertEqual(w.inspect_w(raw), p.deny(reason))

    def test_structure_never_permit(self):
        self.check(example(),"HOLD_W_SYNTHETIC_TRACE_ONLY")

    def test_join(self):
        for field in ("observer", "attempt"):
            x=example(); x["lease"][field]=r("other"); self.check(x,"HOLD_W_IDENTITY")
        x=example(); x["lease"]["cursor_ref"]=r("object"); self.check(x,"HOLD_W_ALIAS")
        x=example(); x["preparation"]=fixture(False); self.check(x,"HOLD_W_HISTORY")
        x=example(); x["preparation"]["scope"]["boot_ref"]=r("other"); self.check(x,"HOLD_W_PREPARATION")
        x=example(); x["lease"]["authorization"]=r("new"); self.check(x)
        x=example(); x["lease"]["exclusive_until_tick"]=True; self.check(x,"HOLD_W_LEASE")

    def test_transition(self):
        for i in range(3):
            for field, value in (("provider_ref",r("other")),("object_ref",r("other")),
                                 ("revocation_ref",r("other")),("revoked",True),("revoked",0),
                                 ("cursor_ref",r("other")),("offset",False),("lease_binding",r("other"))):
                with self.subTest(i=i, field=field, value=value):
                    x=example(); x["trace"][i][field]=value; self.check(x)
        for key, value in (("got",32),("got",34),("consume_count",True),("consume_count",2),
                           ("digest",r("other")),("outcome","UNKNOWN"),("outcome","DENIED")):
            x=example(); x["trace"][1][key]=value; self.check(x)

    def test_incomplete(self):
        for sequence in [(0,1), (0,1,1,2), (0,2,1), (0,1,1)]:
            x=example(); x["trace"]=[x["trace"][i] for i in sequence]; self.check(x)
        x=example(); x["trace"][1]["raw"]="never"; self.check(x)

    def test_clock(self):
        for i, t in ((0,0),(1,99),(1,104),(2,104),(2,True),(2,1<<64)):
            x=example(); x["trace"][i]["tick"]=t; self.check(x,"HOLD_W_CLOCK")

    def test_envelope(self):
        x=example(); x["origin"]="live"; self.check(x,"HOLD_W_INPUT")
        x=example(); x["effect_sha256"]=r("other"); self.check(x,"HOLD_W_INPUT")
        self.check(b'{"a":1,"a":2}',"HOLD_W_INPUT")
        self.check(b' '*24577,"HOLD_W_INPUT")
