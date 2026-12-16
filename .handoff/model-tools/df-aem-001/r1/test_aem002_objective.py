"""Objective work projection, stage separation, and historical source binding."""
import hashlib
import json
import unittest

import aem002 as aem
import aem002_objective as objective
import strategy
import test_aem002 as base


class EvaluationFacts(unittest.TestCase):
    def setUp(self):
        self.fixture = base.TestAem002()
        self.fixture.setUp()
        self.root = strategy.RAW+base.H+"/"
        self.main = self.root+base.REC
        self.body = dict(task=base.T, status="bounded",
                         authorization={"dispatch_count":0,"run_authorization_consumed":False},
                         work={"new_code":False,"new_tests":0,"checked_context":["actual component"],
                               "checked_catalog":[{"tool":"sample","usage":"read"}]},
                         acceptance={"added":0,"qualified":False},
                         resources={"agents":2,"cost":None,"model_actual":"UNVERIFIED"})
        self.fixture.src[self.main] = base.encode(self.body)

    def packet(self, mode="full", expand=()):
        return self.fixture.collect(at=base.H,mode=mode,expand=expand)

    def test_bound_negative_and_unknown_facts_survive_into_both_outputs(self):
        for mode in ("brief","full"):
            p=self.packet(mode)
            facts=p["receipts"][0]["facts"]
            for section in ("work","authorization","acceptance","resources"):
                self.assertEqual(self.body[section],facts[section])
            self.assertIn('"new_code": false',aem.markdown(p))
            self.assertIn('"cost": null',aem.markdown(p))
            self.assertEqual(hashlib.sha256(self.fixture.src[self.main]).hexdigest(),
                             p["objective_receipts"][0]["sha256"])
            self.assertIn("archive_report_not_independent_verification",aem.markdown(p))

    def test_explicit_mixed_receipt_never_exposes_hidden_fields_until_compare(self):
        secret = "BLINDED_REVIEW"
        self.body.update(cold={"scores":[secret]},self={"score":secret},
                         E14=secret, restore={"next_prompt":secret},
                         A={"prior":[secret]},assessment=secret)
        self.body["work"]["actions"]=[{"reviewScore":secret,"actual":False},
                                       {"future_task":secret,"strategy":secret}]
        self.body["resources"]["oldAdvice"]=secret
        self.fixture.src[self.main]=base.encode(self.body)
        key=base.H+":"+base.REC
        p=self.packet(expand=(key,))
        self.assertNotIn(key,p["originals"])
        self.assertNotIn(secret,json.dumps(p))
        self.assertNotIn(secret,aem.markdown(p))
        self.assertIs(p["staged_excerpts"][0]["excerpt"]["work"]["actions"][0]["actual"],False)
        compare=self.packet("compare",(key,))
        self.assertIn(secret,compare["originals"][key])

    def test_aliases_and_nested_work_facts_are_retained(self):
        data={"taskId":"Task","actualWork":{"logs":["counted"],"selfEvaluation":"hidden"},
              "resourceUsage":{"paid_calls":0},"testResults":{"case":"88/100"}}
        projected = objective._project(data)
        self.assertEqual(projected,{"taskId":"Task","actualWork":{"logs":["counted"]},
                                    "resourceUsage":{"paid_calls":0},"testResults":{"case":"88/100"}})

    def test_owner_disposition_and_scope_reference_kept_but_mixed_advice_is_excerpt(self):
        data={"decision_id":"D","disposition":"ADOPTED_SCOPE_ONLY", "authorized":False,
              "referenced_proposal":{"commit":base.H,"path":"contract.md"}}
        original=json.dumps(data)
        key=base.H+":owner.json"
        role={key:"owner_decision"}
        self.assertEqual(objective.stage({key:original},role,False),({key:original},[]))
        mixed=json.dumps(dict(data,minimum_next="old guidance"))
        alias=base.B+":owner.json"
        full, staged=objective.stage({key:mixed,alias:mixed},{**role,alias:"owner_decision"},False)
        self.assertFalse(full)
        self.assertEqual(len(staged),1)
        self.assertEqual(staged[0]["also_at"],[alias])
        self.assertEqual(staged[0]["excerpt"],data)
        self.assertEqual(staged[0]["sha256"],hashlib.sha256(mixed.encode()).hexdigest())

    def test_exact_prior_rounds_no_gaps_backfill_or_unrelated_history(self):
        state=self.root+".handoff/STATE.json"
        doc=json.loads(self.fixture.src[state])
        history=doc["global_state"]["w07"]={}
        history["R81"]={"receipt":base.REC}
        for n in (82,80,79,78):
            task="Task-"+str(n)
            path=f".handoff/checkpoints/{task}/receipt.json"
            history["R"+str(n)]={"receipt":path}
            self.fixture.src[self.root+path]=base.encode({"task":task if n!=79 else "mismatch",
                                                        "work":{"checked":n}, "cold":{"scores":[99]}})
        self.fixture.src[state]=base.encode(doc)
        self.assertEqual(len(self.packet("brief")["objective_receipts"]),1)
        rows=self.packet()["objective_receipts"]
        self.assertEqual([r["relation"] for r in rows],["current","R80","R79"])
        self.assertEqual(rows[1]["facts"]["work"]["checked"],80)
        self.assertNotIn("cold",rows[1]["facts"])
        self.assertNotIn("facts",rows[2])
        self.assertEqual(rows[2]["evidence"],"identity_mismatch")
        self.assertFalse(any("Task-82/" in url or "Task-78/" in url for url in self.fixture.calls))

    def test_size_bound_discloses_deferral_without_partial_negative_text(self):
        data={"work":{"checked":"x"*16000+" incomplete"},"acceptance":{"added":0}}
        facts, omitted=objective._bounded(data,False)
        self.assertEqual(omitted,["work"])
        self.assertEqual(facts,{"acceptance":{"added":0}})


if __name__=="__main__":
    unittest.main()
