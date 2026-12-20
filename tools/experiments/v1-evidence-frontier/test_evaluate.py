"""Frozen model controls; not field observations or evidence of net benefit."""
import unittest
from pathlib import Path
from evaluate import evaluate, parse

HERE = Path(__file__).parent
HOST = "fit_existing_host_and_current_stale_probe"
KEEPER = "one_existing_independent_keeper_probe"
JOINT = "joint_occurrence"
PROVIDER = "one_real_provider_trial"
HOST_GATES = ("eligible_named_host","host_trial_authorized","programmatic_private_binding","live_host_read_grant_at_retrieval")
KEEPER_GATES = ("named_independent_keeper","scoped_observer_reader_grant")

def case():
    return parse((HERE/"current-public.json").read_bytes())

def assumed(c,*keys,state="PASS"):
    for k in keys:
        c["facts"][k].update(state=state,evidence=["COUNTERFACTUAL_NOT_FIELD_EVIDENCE"])

class EvidenceTest(unittest.TestCase):
    def test_sdk_not_real_host(self):
        x=evaluate(case())
        self.assertEqual(x["goals"]["conversation"]["state"],"UNKNOWN")
        self.assertEqual(x["candidates"]["known_local_sdk_141"]["state"],"HISTORICAL")
        self.assertEqual(x["review_queue"],[])
        self.assertFalse(x["execution_authorized"])

    def test_out_of_scope_does_not_open(self):
        x=evaluate(case())
        wrong=x["candidates"]["do_not_copy_abstract_sdk_to_host"]
        self.assertEqual(wrong["state"],"HOLD")
        self.assertEqual(wrong["blockers"][0]["reason"],"SCOPE_MISMATCH")

    def test_goal_cannot_accept_output_from_wrong_scope(self):
        c=case()
        assumed(c,*c["goals"]["conversation"]["required"])
        c["facts"]["actual_host_exact_current"]["scope"]="ordinary_local_141"
        a=evaluate(c)
        self.assertEqual(a["goals"]["conversation"]["state"],"UNKNOWN")
        self.assertEqual(a["goals"]["conversation"]["blockers"][0]["reason"],"SCOPE_MISMATCH")

    def test_wrong_scope_route_cannot_cover_a_goal_even_with_matching_facts(self):
        c=case()
        scope="ordinary_local_141"
        route=next(x for x in c["candidates"] if x["id"] == HOST)
        route["scope"]=scope
        for key in route["required"] + route["produced"]:
            c["facts"][key]["scope"]=scope
        assumed(c,*HOST_GATES)
        a=evaluate(c)
        self.assertEqual(a["candidates"][HOST]["state"],"HOLD")
        self.assertTrue(a["candidates"][HOST]["output_scope_mismatch"])
        self.assertEqual(a["goals"]["conversation"]["minimal_missing_evidence_sets"],[])
        self.assertEqual(a["goals"]["joint_v1_evidence"]["minimal_missing_evidence_sets"],[])

    def test_host_readiness_is_local_not_outcome(self):
        c=case()
        before=evaluate(c)
        assumed(c,*HOST_GATES)
        a=evaluate(c)
        self.assertEqual(a["review_queue"],[HOST])
        self.assertEqual(a["goals"]["conversation"]["state"],"UNKNOWN")
        self.assertEqual(a["goals"]["custody"], before["goals"]["custody"])
        self.assertEqual(a["candidates"][PROVIDER]["state"],"HOLD")

    def test_same_admin_is_not_custody(self):
        x=evaluate(case())
        self.assertEqual(x["candidates"]["known_linux_142"]["state"],"HISTORICAL")
        self.assertEqual(x["goals"]["custody"]["state"],"UNKNOWN")

    def test_keeper_readiness_is_local_not_outcome(self):
        c=case()
        before=evaluate(c)
        assumed(c,*KEEPER_GATES)
        a=evaluate(c)
        self.assertEqual(a["review_queue"],[KEEPER])
        self.assertEqual(a["goals"]["custody"]["state"],"UNKNOWN")
        self.assertEqual(a["goals"]["conversation"],before["goals"]["conversation"])

    def test_disjoint_passes_are_not_same_occurrence(self):
        c=case()
        for k in ("conversation","provider","custody"):
            assumed(c,*c["goals"][k]["required"])
        a=evaluate(c)
        self.assertEqual([a["goals"][key]["state"] for key in ("conversation","provider","custody")],["PASS"]*3)
        self.assertEqual(a["candidates"][JOINT]["state"],"HOLD")
        self.assertEqual(a["goals"]["joint_v1_evidence"]["state"],"UNKNOWN")
        self.assertIn("actual_same_occurrence_link",a["goals"]["joint_v1_evidence"]["minimal_missing_evidence_sets"][0])

    def test_retrieval_grant_revoked_despite_unchanged_version(self):
        c=case()
        assumed(c,*HOST_GATES)
        self.assertEqual(evaluate(c)["review_queue"],[HOST])
        assumed(c,"live_host_read_grant_at_retrieval",state="FAIL")
        a=evaluate(c)
        self.assertEqual(a["candidates"][HOST]["state"],"CONTRADICTED")
        self.assertEqual(a["goals"]["conversation"]["state"],"UNKNOWN")
        self.assertEqual(a["review_queue"],[])

    def test_parse_fail_closed(self):
        with self.assertRaises(ValueError):
            parse('{"facts":{},"facts":{}}')
        c=case()
        c["candidates"][0]["cost"]=True
        with self.assertRaises(ValueError):
            evaluate(c)

if __name__=="__main__":
    unittest.main()
