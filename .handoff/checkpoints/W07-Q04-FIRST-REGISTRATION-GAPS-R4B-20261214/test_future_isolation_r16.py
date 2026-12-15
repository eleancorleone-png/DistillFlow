"""Only deterministic synthetic projections. No paths or clocks from the host."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import future_isolation_r16 as f

p = f.p


def raw(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("ascii")


def setup():
    old_packet = dict(schema="Q04.OFFLINE.PREPARATION.R1", origin="synthetic_only",
                      scope={k:p.identity(k) for k in p.SCOPE},
                      history=dict(state="UNKNOWN", attempt_ref=None, readbacks=None),
                      reviews=dict.fromkeys(p.REVIEWS), enrollment=dict.fromkeys(p.STAGE),
                      providers=dict.fromkeys(p.PORTS))
    review = {k:p.identity(k) for k in f.PINS}
    review.update(schema=f.SCHEMA, legacy_packet=p.identity(old_packet), revoked_through=9,
                  first_new_epoch=10, not_before=100, expires=200)
    old, new = ({k:p.identity([name,k]) for k in f.DOMAINS} for name in ("past","future"))
    bridge = [p.identity(n) for n in range(3)]
    inventory = dict(old=old, future=new, transit=bridge,
                     edges=[[old["restore"],bridge[0]], [bridge[0],bridge[1]], [bridge[1],bridge[0]],
                            [new["executor"],bridge[2]], [bridge[2],new["effect"]]])
    return old_packet, review, inventory


def observe(review, inventory):
    review = dict(review, inventory=p.identity(inventory))
    pin = p.identity(review)
    nodes = [*inventory["old"].values(), *inventory["future"].values(), *inventory["transit"]]
    v = dict(schema=f.SCHEMA, context=pin, tick=100, challenge=review["challenge"], **inventory,
             legacy_activity=dict.fromkeys(f.ACTIVITY,0), min_epochs=dict.fromkeys(nodes,10))
    w = deepcopy(v)
    w.update(tick=102, challenge=review["confirm"])
    return review, v, w


class Future(unittest.TestCase):
    def check(self, expected, packet, review, v, w, now=103, pin=None):
        convert = lambda o: o if type(o) is bytes else raw(o)
        result = f.inspect_future(*map(convert,(packet,review,v,w)), now=now,
                                  expected_review=p.identity(review) if pin is None else pin)
        self.assertEqual(result, p.deny("HOLD_" + expected, history="UNKNOWN",
                                      history_resolved=False, authority=False, dispatch=False,
                                      registered=False, accepted=False, future_qualified=False))

    def test_valid_graph_preserves_r4b_hold(self):
        packet, review, inventory = setup()
        original = raw(packet)
        self.check("SYNTHETIC_DISJOINT_MODEL_ONLY", original, *observe(review,inventory))
        self.assertEqual(p.inspect(original)["reason"],"HOLD_ORIGINAL_READBACK_ONLY")
        self.assertEqual(raw(packet), original)

    def test_same_effect_different_target_and_roles(self):
        packet, review, inv = setup()
        inv["future"]["effect"] = inv["old"]["effect"]
        self.check("IDENTITY_ALIAS",packet,*observe(review,inv))

    def test_hidden_transitive_restore_path_and_reverse(self):
        for a,b in ((1,2),(2,0)):
            packet, review, inv = setup()
            inv["edges"].append([inv["transit"][a],inv["transit"][b]])
            self.check("SHARED_REACHABLE_EFFECT",packet,*observe(review,inv))

    def test_common_upstream_and_unclassified(self):
        packet, review, inv = setup()
        node = p.identity("service")
        inv["transit"].append(node)
        self.check("UNCLASSIFIED_RESOURCE",packet,*observe(review,inv))
        inv["edges"].extend([[node,inv["old"]["ledger"]],[node,inv["future"]["authority"]]])
        self.check("SHARED_DEPUTY",packet,*observe(review,inv))

    def test_old_activity_at_either_cut(self):
        packet, review, inv = setup()
        for name in f.ACTIVITY:
            for i in (1,2):
                args = observe(review,inv)
                args[i]["legacy_activity"][name] = 1
                self.check("LIVE_OR_UNCONTAINED",packet,*args)

    def test_late_epoch_rollback_and_missing_floor(self):
        packet, review, inv = setup()
        pin, v, w = observe(review,inv)
        w["min_epochs"][inv["old"]["restore"]] = 9
        self.check("FENCE_GAP",packet,pin,v,w)
        del w["min_epochs"][inv["old"]["restore"]]
        self.check("INVALID_OR_INCOMPLETE",packet,pin,v,w)
        review["first_new_epoch"] = 9
        self.check("EPOCH_OVERLAP",packet,*observe(review,inv))

    def test_stale_or_cross_cut_observation(self):
        packet, review, inv = setup()
        pin,v,w = observe(review,inv)
        self.check("CROSS_CUT_OR_CHALLENGE",packet,pin,v,v)
        self.check("CROSS_CUT_OR_CHALLENGE",packet,pin,v,dict(w,context=p.identity(3)))
        self.check("STALE_OR_UNORDERED",packet,pin,v,w,now=200)
        self.check("STALE_OR_UNORDERED",packet,pin,v,dict(w,tick=100))
        self.check("SCOPE_OR_REVIEW",packet,pin,v,w,pin=p.identity("another review"))

    def test_dropped_inventory_at_confirmation(self):
        packet, review, inv = setup()
        pin,v,w = observe(review,inv)
        w["edges"].pop()
        self.check("INVENTORY_DRIFT",packet,pin,v,w)

    def test_noncanonical_ambiguous_or_incomplete_payloads(self):
        packet, review, inv = setup()
        pin,v,w = observe(review,inv)
        for x in (raw(w)+b" ", b'{"tick":1,'+raw(w)[1:], dict(w,tick=True),
                  dict(w,legacy_activity={}),dict(w,edges=[["missing","target"]]),
                  dict(w,legacy_activity=dict(w["legacy_activity"],pending_io=False))):
            self.check("INVALID_OR_INCOMPLETE",packet,pin,v,x)

    def test_no_legacy_replacement(self):
        packet, review, inv = setup()
        review["future_scope"] = packet["scope"]["scope_ref"]
        self.check("SCOPE_OR_REVIEW",packet,*observe(review,inv))
        packet["origin"] = "real"
        self.check("NOT_UNKNOWN_PROFILE",packet,*observe(review,inv))


if __name__ == "__main__":
    r = unittest.main(exit=False).result
    if not r.wasSuccessful() or not r.testsRun or r.skipped or r.expectedFailures or r.unexpectedSuccesses:
        raise SystemExit(1)
    print(json.dumps(dict(passed=r.testsRun,scope="synthetic_only",history="UNKNOWN",
                          decision="HOLD",registered=False,accepted=False,retry=False,
                          future_qualified=False)))
