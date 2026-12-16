"""DF-AEM-002-R1 Workflow bindings and scoped evidence regressions."""
import unittest

import test_strategy as prior

H = prior.HEAD
T = "DF6-W07-Q04-PERSONAL-R53"
P = ".handoff/checkpoints/" + T + "/integration-receipt.json"
AGE = "DF6-W07-Q03-RT-R42"
OLD = ".handoff/checkpoints/" + AGE + "/receipt.json"


class Binding(unittest.TestCase):
    def setUp(self):
        u = self.f = prior.Output()
        u.setUp()
        u.out["task_id"] = T
        u.packet["current"] = {"task_id":T}
        u.packet["completed_record"] = {
            "task_id":T,"receipt":P,"whole_W07_closed":False}
        u.packet["prompt_bindings"] = [
            {"ref":H,"path":prior.DOC,"task":T,"execution_proven":False}]
        self.add(T,P,role="current",indexed=True,
                 reported_gates={"formal":{"accepted":False, "qualification":False}})

    def add(self, task, path, **kw):
        self.f.packet["read_manifest"].append({"ref":H,"path":path,"status":"fetched"})
        self.f.out["evidence"].append({"ref":H,"path":path,"scope":"structured reported"})
        self.f.packet.setdefault("receipt_records",[]).append(
            dict(ref=H,path=path,task=task,assessment="source_bound_report",**kw))
        return H+":"+path

    def test_current_task_match_and_unrelated_id_rejects(self):
        self.assertEqual(self.f.errors(),[])
        self.f.out["task_id"]="TOTALLY-UNRELATED-TASK"
        self.assertIn("task_identity_mismatch", self.f.errors())

    def test_no_id_collapse_for_valid_next_round(self):
        self.f.row.update(unit="Q04 Personal",effect="read_only_review")
        self.f.out["next"].update(task_id="DF6-W07-Q04-PERSONAL-R54",based_on_task_id=T,
             relation="continuation",refs=[H+":"+P],scope_id="Q04.PERSONAL")
        self.assertEqual(self.f.errors(),[])
        self.f.out["next"]["based_on_task_id"]="UNRELATED"
        self.assertIn("unbound_next_task", self.f.errors())

    def test_valid_independent_future_does_not_promote_existing_task(self):
        tool=self.add("DF-AEM-002-R1", ".handoff/checkpoints/DF-AEM-002-R1/receipt.json")
        self.f.row.update(unit="AEM",refs=[H+":"+prior.DOC,tool],effect="implementation")
        self.f.out["next"].update(task_id="DF-AEM-002-R2",relation="independent",
             refs=[tool],scope_id="AEM",effect="implementation")
        self.assertEqual(self.f.errors(),[])
        self.f.out["next"]["scope_id"]="W08"
        self.assertIn("unbound_next_task", self.f.errors())

    def test_historical_score_has_own_receipt(self):
        cited=self.add(AGE,OLD)
        ev=dict(kind="external",status="complete",task_id=AGE,refs=[cited],total=80,
                dimensions={k:{"score":8,"basis":"fixture"} for k in (
                "instruction","continuity","progress","problem_solving","delegation",
                "implementation","evidence","sustained_execution")},comparison="none",disposition="CONTINUE")
        self.f.out["evaluation"]=ev
        self.assertEqual(self.f.errors(),[])
        ev["refs"]=[H+":"+P]
        self.assertIn("evaluation_subject_unverified",self.f.errors())

    def test_alias_does_not_evade_explicit_negative_or_freeze(self):
        self.f.row.update(unit="Q04 Personal",knowledge="verified",acceptance="accepted")
        self.assertIn("contradicts_explicit_nonacceptance:Q04.PERSONAL",self.f.errors())
        self.f.row.update(unit="DF.W07.Q04.PERSONAL.REVIEW/0.1",scope_id="Q04.PERSONAL")
        self.assertIn("contradicts_explicit_nonacceptance:Q04.PERSONAL",self.f.errors())
        self.f.row.update(unit="Q01 个人版",scope_id="Q01.PERSONAL",acceptance="hold")
        self.f.packet["gate_records"]={"Q01":["frozen"]}
        self.assertIn("explicit_hold_conflict:Q01.PERSONAL",self.f.errors())

    def test_distinct_real_positive_scope_does_not_reject_everything(self):
        selected=self.add("DF-W07-Q02-PERSONAL","./Q02-accept.json",
                          scope_id="Q02.PERSONAL",acceptance_proven=True,reported_gates={"formal":{"accepted":True}})
        self.f.row.update(unit="Q02 Personal v1.0",scope_id="Q02.PERSONAL",
                          knowledge="verified",acceptance="limited",refs=[H+":"+prior.DOC,selected])
        self.assertEqual(self.f.errors(),[])
        self.f.packet["receipt_records"][-1]["acceptance_proven"]=False
        self.assertIn("unverified_scope_effect:Q02.PERSONAL",self.f.errors())
        self.f.row.update(unit="unknown presentation",scope_id="Q01.PERSONAL")
        self.assertIn("unverified_scope_effect:Q01.PERSONAL",self.f.errors())

    def test_effect_specific_missing_source_does_not_block_other_lane(self):
        self.f.packet["diagnostics"]=[{"severity":"blocking","claim":"Q04:qualification",
            "scope_id":"Q04.PERSONAL","effect":"independent_qualification","ref":H,
            "path":"witness.json","status":"unavailable"}]
        self.f.packet["gaps"]=["witness.json"]
        self.f.row.update(unit="Q04 Personal",effect="read_only_review")
        self.assertEqual(self.f.errors(),[])
        self.f.row.update(effect="independent_qualification")
        self.assertIn("evidence_gap_affects_claim:Q04.PERSONAL",self.f.errors())
        self.f.row.update(unit="Q03 RT Personal",effect="read_only_review")
        self.assertEqual(self.f.errors(),[])

    def test_governance_mirror_drift_does_not_contaminate_other_fields(self):
        self.f.packet["diagnostics"]=[{"severity":"needs_sync","claim":"governance_mirror",
            "ref":H,"path":prior.STATE,"status":"needs_sync"}]
        self.f.packet["gaps"]=["governance_mirror"]
        key=H+":"+prior.STATE
        self.f.out["evidence"].append({"ref":H,"path":prior.STATE,"scope":"separate status"})
        self.f.out["facts"][0]["refs"].append(key)
        self.f.row.update(unit="Q04 Personal",refs=[H+":"+prior.DOC,key],effect="read_only_review")
        self.assertEqual(self.f.errors(),[])

    def test_alias_cannot_turn_admin_bootstrap_into_run(self):
        self.f.packet["gate_records"]={"R51":["bootstrap pending"],"OD02":["unused"]}
        self.f.row.update(unit="Q03 Personal RT/1.1",effect="formal_run")
        self.assertIn("explicit_hold_conflict:Q03.RT.PERSONAL",self.f.errors())
        self.f.row.update(effect="read_only_review")
        self.assertEqual(self.f.errors(),[])

    def test_dispatch_alias_from_packet_is_scoped(self):
        self.f.packet["diagnostics"]=[{"severity":"blocking","claim":"owner_decision",
            "scope_id":"Q03-RT","effect":"dispatch","ref":H,"path":"OD02.json",
            "status":"unavailable"}]
        self.f.row.update(unit="Q03 RT Personal",effect="formal_run")
        self.assertIn("evidence_gap_affects_claim:Q03.RT.PERSONAL",self.f.errors())
        self.f.row.update(effect="read_only_review")
        self.assertEqual(self.f.errors(),[])


class SameIdBoundary(unittest.TestCase):
    def test_W08_effect_cannot_hide_under_same_Q04_identity(self):
        from check import _bind_task
        pin="a"*40
        target="DF6-W07-Q04-EXAMPLE"
        ref=pin+":.handoff/STATE.json"
        packet={"current":{"task_id":target}}
        row={"unit":"Q04 Personal","action":"integrate","effect":"implementation","refs":[ref]}
        out={"task_id":target,"next":{"task_id":target,"based_on_task_id":target,
             "relation":"continuation","status":"proposed","scope_id":"W08","refs":[ref]}}
        faults=[]
        _bind_task(out,packet,[row],faults,{ref},set(),set())
        self.assertIn("next_scope_mismatch",faults)
        faults.clear()
        out["next"]["scope_id"]="Q04 Personal"
        out["next"]["effect"]="implementation"
        _bind_task(out,packet,[row],faults,{ref},set(),set())
        self.assertEqual(faults,[])

if __name__=="__main__":
    unittest.main()
