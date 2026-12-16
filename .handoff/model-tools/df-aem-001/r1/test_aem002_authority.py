"""R2 Owner decisions: exercise the actual collector; no trial or W07 effects."""
from hashlib import sha256
import json
import unittest

import aem002_refresh as refresh
import aem002_authority as authority
import test_aem002 as old
import strategy

CUT = old.H
RAW = strategy.RAW + CUT + "/"
SCOPE = ".handoff/checkpoints/DEMO/owner-scope-decision.json"
RUN = ".handoff/checkpoints/DEMO/owner-run-authorization.json"
PROFILE = "DF.W07.Q03-RT.PERSONAL.TEST/9.1"


class Authority(unittest.TestCase):
    def setUp(self):
        self.test = old.TestAem002()
        self.test.setUp()
        self.state = json.loads(self.test.src[RAW + ".handoff/STATE.json"])
        self.task = self.state["current_task"]
        self.scope = self.task[authority.SCOPE] = dict(id="DEMO-OD31", record=SCOPE,
            disposition="ADOPTED_SCOPE_ONLY", profile=PROFILE,
            new_runtime_authorized=False, qualification="HOLD", formal_acceptance="HOLD")
        self.trial = self.task[authority.TRIAL] = dict(id="DEMO-OD32", record=RUN,
            owner_trial_authorized=True, run_dispatched=False, technical_admission_satisfied=False)
        self.scope_doc = dict(decision_id=self.scope["id"], profile=PROFILE,
            disposition="ADOPTED_SCOPE_ONLY", decided_at="2026-06-21T10:40:00+08:00",
            authorized_new_runtime=False, independent_qualification="HOLD", formal_acceptance="HOLD")
        self.issued = dict(decision_id=self.trial["id"], profile=PROFILE, scope_decision=SCOPE,
            decided_at="2026-06-21T11:42:35+08:00", trial_scope="one bounded event",
            owner_trial_authorized=True, technical_admission_satisfied=False,
            run_dispatched=False, formal_acceptance="HOLD")
        self.state["global_state"]["w07"]={"R00":dict(receipt=".handoff/checkpoints/DEMO/receipt.json",
            owner_trial_authorization=dict(self.trial))}

    def collect(self, **extra):
        self.test.src[RAW + RUN] = old.encode({**self.issued, **extra})
        self.test.src[RAW + SCOPE] = old.encode(self.scope_doc)
        self.test.src[RAW + ".handoff/STATE.json"] = old.encode(self.state)
        self.test.src[RAW + ".handoff/NEXT_TASK.json"] = old.encode({"current_w07_personal":self.task})
        return self.test.collect(at=CUT)

    def event(self, kind, **flags):
        records = self.trial.setdefault("transitions", [])
        previous = records[-1]["sha256"] if records else sha256(old.encode(self.issued)).hexdigest()
        number = len(records)
        event = dict(kind=kind, decision_id=self.trial["id"], profile=PROFILE,
            effective_at=f"2026-06-21T12:{number:02}:00+08:00", previous_sha256=previous)
        event.update(flags)
        receipt = dict(task="BRAVO" + str(number), authorization_event=event)
        name = "receipt.json"
        if kind in ("revocation","acceptance"):
            name = "owner-decision.json"
            receipt["decision_id"] = "OWNER-" + str(number)
        path = ".handoff/checkpoints/" + receipt["task"] + "/" + name
        self.test.src[RAW + path] = raw = old.encode(receipt)
        records.append(dict(path=path, sha256=sha256(raw).hexdigest()))

    def test_same_id_same_original_contradictions(self):
        for key,value in (("owner_trial_authorized",False),("run_dispatched", True),
                          ("technical_admission_satisfied",True),("owner_trial_authorized",1),
                          ("revoked",True),("formal_acceptance","ACCEPTED"),
                          ("profile","BAD/0.0"),("scope_decision",RUN),("consumed",True)):
            with self.subTest(field=key):
                p = self.collect(**{key:value})
                self.assertTrue(any(c.startswith("authority_content_mismatch") for c in p["conflicts"]))
                self.assertEqual(p["current"][authority.TRIAL]["status"], "HOLD")
                self.assertEqual(p["current"]["task_id"], old.T)
                self.assertFalse(p["execution_authorized"])
                self.assertEqual(refresh.status_packet(p, CUT), "PACKET_BLOCKED")

    def test_issue_and_scope_are_not_the_same_event(self):
        p = self.collect()
        self.assertTrue(p["authority_checks"][authority.TRIAL]["reported"]["owner_trial_authorized"])
        self.assertFalse(p["authority_checks"][authority.SCOPE]["reported"]["new_runtime_authorized"])
        self.assertFalse(p["execution_authorized"])
        self.scope_doc.update(authorized_new_runtime=True)
        self.assertEqual(self.collect()["current"][authority.TRIAL]["status"],"HOLD")

    def test_later_admission_dispatch_and_retained_issuance(self):
        self.event("admission",technical_admission_satisfied=True)
        self.event("dispatch",dispatch_count=1,request_id="request-42")
        self.trial.update(technical_admission_satisfied=True, run_dispatched=True, consumed=True)
        p = self.collect()
        check = p["authority_checks"][authority.TRIAL]
        self.assertFalse(check["issuance"]["run_dispatched"])
        self.assertTrue(check["reported"]["consumed"])
        self.assertIn("reported_consumed_no_redispatch", p["gate_records"]["OD32"])
        self.assertNotIn("unused_not_a_dispatch_grant", p["gate_records"]["OD32"])
        self.assertFalse(p["execution_authorized"])
        self.event("dispatch",dispatch_count=1,request_id="request-43")
        self.assertEqual(self.collect()["current"][authority.TRIAL]["status"], "HOLD")

    def test_later_revocation_is_not_a_dispatch_or_new_grant(self):
        self.event("revocation",revoked=True)
        self.trial.update(owner_trial_authorized=False,revoked=True)
        report = self.collect()["authority_checks"][authority.TRIAL]
        self.assertFalse(report["reported"]["owner_trial_authorized"])
        self.assertTrue(report["issuance"]["owner_trial_authorized"])
        self.trial["transitions"][0]["sha256"] = "0"*64
        self.assertEqual(self.collect()["current"][authority.TRIAL]["status"], "HOLD")

    def test_no_unbound_retroactive_or_cross_scope_changes(self):
        for bad in ({"previous_sha256":"0"*64},{"effective_at":"2025-03-02T12:00:00Z"},
                    {"decision_id":"WRONG"},{"profile":"BAD/0.0"}):
            with self.subTest(change=bad):
                self.trial["transitions"] = []
                self.event("admission",technical_admission_satisfied=True,**bad)
                self.trial.update(technical_admission_satisfied=True)
                p = self.collect()
                self.assertEqual(p["current"][authority.TRIAL]["status"],"HOLD")
                self.assertNotIn("reported", p["authority_checks"][authority.TRIAL])

    def test_scope_specific_independent_candidate_fact(self):
        commit = "a"*40
        self.task["q04_candidate"] = dict(product_commit=commit,accepted=False,qualified=False)
        self.test.src[RAW+old.REC] = old.encode(dict(task=old.T,
            candidate={"commit":commit},formal={"accepted":True,"qualification":False}))
        p = self.collect()
        self.assertTrue(any(d.get("field")=="accepted" and d.get("scope_id")=="Q04" for d in p["diagnostics"]))
        self.assertTrue(p["current"][authority.TRIAL]["owner_trial_authorized"])


if __name__=="__main__":
    unittest.main()
