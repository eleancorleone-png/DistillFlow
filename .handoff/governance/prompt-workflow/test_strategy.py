"""Offline regression tests for DF-PROMPT-WORKFLOW-001 v1.1."""
import copy
import json
from pathlib import Path
import sys
import unittest

from jsonschema import Draft202012Validator

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "model-tools/df-aem-001/r1")]
import check
import strategy as aem
import trial

BASE, HEAD = "1"*40, "2"*40
DOC = ".handoff/checkpoints/T53/execution-prompt.md"
STATE = ".handoff/STATE.json"
TASK = dict(task_id="T52", receipt="checkpoints/T52/integration-receipt.json",
            product_commit=HEAD, conditional_handoff=dict(path="checkpoints/T52/conditional-handoff.md"))


class Strategy(unittest.TestCase):
    def setUp(self):
        self.state = dict(current_task=copy.deepcopy(TASK),
                          global_state=dict(w07=dict(legacy={}), baseline=dict(
                              governance=dict(current_clause_C=dict(ref=HEAD,path="C.md",version="2.5")),
                              prd=dict(sha256="f"*64),plan=dict(sha256="d"*64))))
        self.next = dict(current_w07_personal=copy.deepcopy(TASK))
        self.documents = {
            STATE: self.state, ".handoff/NEXT_TASK.json": self.next,
            ".handoff/AGENTS.md": "\n".join(
                f"| {k} | v2.5 | [doc](https://github.com/{aem.nav.REPO}/blob/{HEAD}/{k}.md) | scope |"
                for k in aem.STATIC),
            ".handoff/"+TASK["receipt"]: dict(task="T52", candidate=dict(commit=HEAD)),
            ".handoff/"+TASK["conditional_handoff"]["path"]: "Wait for deployment.", DOC: "# T53\nPropose integration."}
        self.diff = dict(status="ahead", merge_base_commit=dict(sha=BASE),
                         files=[dict(filename=DOC, status="added")])
        self.heads = [HEAD, HEAD]

    def read(self, url):
        if url == aem.API+"git/ref/heads/dev-handoff":
            value = dict(object=dict(sha=self.heads.pop(0)))
        elif url == aem.API+"compare/"+BASE+"..."+HEAD:
            value = self.diff
        else:
            self.assertTrue(url.startswith(aem.RAW+HEAD+"/"))
            path = url[len(aem.RAW+HEAD+"/"):]
            if path not in self.documents:
                raise FileNotFoundError(path)
            value = self.documents[path]
        return (value if isinstance(value,str) else json.dumps(value)).encode()

    def packet(self, reveal=False):
        return aem.packet(HEAD, BASE, reveal, read=self.read)

    def test_delta_and_first_pass(self):
        p = self.packet()
        self.assertFalse(p["gaps"] or p["conflicts"])
        self.assertEqual(p["prompt_records"], [dict(path=DOC,ref=HEAD,status="document_only")])
        self.assertNotIn("Wait for deployment.", json.dumps(p))
        self.assertNotIn("Propose integration.", json.dumps(p))
        self.assertIn("Propose integration.", json.dumps(self.packet(True)))
        self.assertFalse(p["execution_authorized"])
        self.assertEqual(p["private_sources"]["prd"]["status"], "not_in_public_packet")

    def test_new_unlinked_receipt(self):
        p = ".handoff/checkpoints/T53/integration-receipt.json"
        self.documents[p] = dict(task="T53",status="sample")
        self.diff["files"].append(dict(filename=p,status="added"))
        packet = self.packet()
        self.assertEqual(packet["other_receipts"][0]["task"],"T53")
        self.assertEqual(packet["completed_record"]["task_id"],"T52")

    def test_indexed_prompt_survives_unchanged_head(self):
        row = dict(path=DOC[len(aem.ROOT):],commit=HEAD)
        for d in (self.state["current_task"],self.next["current_w07_personal"]):
            d["archived_prompt"] = row
        p = aem.packet(HEAD, HEAD, read=self.read)
        self.assertEqual(len(p["prompt_records"]),1)

    def test_partial(self):
        del self.documents[".handoff/"+TASK["receipt"]]
        p = self.packet()
        self.assertTrue(p["gaps"])
        self.assertTrue(p["prompt_records"])

    def test_failed_live_recheck_keeps_facts(self):
        def read(url):
            if url == aem.API+"git/ref/heads/dev-handoff" and len(self.heads) == 1:
                raise TimeoutError()
            return self.read(url)
        p = aem.collect(BASE,read=read)
        self.assertIn("head_recheck",p["gaps"])
        self.assertFalse(p["live_rechecked"])
        self.assertTrue(p["prompt_records"])

    def test_drift(self):
        self.state["global_state"]["baseline"]["governance"]["current_clause_C"]["ref"]=BASE
        self.next["current_w07_personal"]["task_id"]="other"
        self.assertEqual(set(self.packet()["conflicts"]),{"clause_C_pin","STATE/NEXT_TASK"})

    def test_wrong_candidate(self):
        self.documents[".handoff/"+TASK["receipt"]]["candidate"]["commit"]=BASE
        self.assertIn("candidate_binding",self.packet()["conflicts"])

    def test_head_move(self):
        self.heads[-1] = BASE
        self.assertIn("head_moved",aem.collect(BASE,read=self.read)["conflicts"])

    def test_history_fork_or_truncation(self):
        for update in (dict(status="diverged"),dict(status="ahead",files=self.diff["files"]*300)):
            self.diff.update(update)
            self.assertEqual(self.packet()["delta_status"],"unknown")

    def test_no_scope_expansion(self):
        self.diff["files"][0]["status"]="removed"
        self.assertEqual(self.packet()["prompt_records"],[])
        with self.assertRaises(ValueError):
            aem.packet("dev-handoff", BASE, read=self.read)

    def test_missing_state_still_collects_delta(self):
        del self.documents[STATE]
        p = self.packet()
        self.assertIn(STATE, p["gaps"])
        self.assertEqual(p["prompt_records"][0]["path"], DOC)

    def test_wrong_version_same_pin(self):
        self.state["global_state"]["baseline"]["governance"]["current_clause_C"]["version"]="2.2"
        self.assertIn("clause_C_pin",self.packet()["conflicts"])

    def test_no_private_input(self):
        self.assertEqual(aem.packet(HEAD, None, read=self.read)["delta_status"],"unknown")
        self.assertNotIn("prd_original",self.packet())


class Output(unittest.TestCase):
    def setUp(self):
        self.validator=Draft202012Validator(json.loads((HERE/"output.schema.json").read_text(encoding="utf-8")))
        self.packet=dict(head=HEAD,live_rechecked=True,delta_status="compared",
                         read_manifest=[dict(ref=HEAD,path=p,status="fetched") for p in (DOC,STATE)],
                         prompt_records=[dict(ref=HEAD,path=DOC,status="document_only")])
        self.row=dict(unit="future",knowledge="reported",blockers=["technical","contract"],
                      action="integrate",acceptance="hold",refs=[HEAD+":"+DOC],test_or_release="Verify the SDK entry")
        self.out=dict(workflow_id="DF-PROMPT-WORKFLOW-001",caller_role="chat",stage="review",
                      baseline_commit=HEAD,task_id="T53",evaluation=None,unverified=["deployment"],
                      facts=[dict(statement="T53 document exists",status="verified",refs=[HEAD+":"+DOC])],
                      evidence=[dict(ref=HEAD,path=DOC,scope="document")],decisions=[self.row],
                      review=dict(status="independently_revised",drafter="A",reviewer="B",changes=["Separate deployment"]),
                      next=dict(status="proposed",goal="SDK integration",prompt="Check and integrate.",
                                wait_condition=None,start_condition="Authorized only"))

    def errors(self):
        self.validator.validate(self.out)
        return check.check(self.out,self.packet)

    def wait(self):
        self.out["next"].update(status="wait",prompt=None,wait_condition="External authorization")

    def test_active_and_frozen(self):
        self.out["decisions"].append(dict(self.row,unit="deploy",action="wait",blockers=["authority"]))
        self.assertEqual(self.errors(),[])
        self.wait()
        self.assertIn("routing_conflict",self.errors())

    def test_permitted_wait(self):
        self.wait()
        self.row.update(action="wait",blockers=["environment"])
        self.assertEqual(self.errors(),[])
        self.packet["delta_status"]="unknown"
        self.assertIn("wait_without_delta",self.errors())

    def test_unsubstantiated(self):
        self.out.update(facts=[],evidence=[])
        self.out["review"].update(drafter=None,reviewer=None)
        self.assertFalse(self.validator.is_valid(self.out))

    def test_same_seat(self):
        self.out["review"]["reviewer"]=" a "
        self.assertIn("independent_seats_missing",self.errors())

    def test_wrong_evidence(self):
        self.out["evidence"][0]["ref"]=BASE
        self.assertTrue({"unbound_source","omitted_prompt","unbound_fact"} <= set(self.errors()))

    def test_invented_acceptance(self):
        self.row.update(knowledge="unknown",acceptance="accepted")
        self.assertIn("unverified_acceptance",self.errors())

    def test_global_acceptance_contradicts_state(self):
        self.packet["completed_record"] = {"whole_W07_closed": False}
        self.row.update(unit="W07", knowledge="verified", acceptance="accepted")
        self.assertIn("contradicts_W07_closure", self.errors())

    def test_wait_omits_new_work(self):
        self.wait()
        self.row.update(action="wait",blockers=["authority"],refs=[HEAD+":"+STATE])
        self.out["evidence"].append(dict(ref=HEAD,path=STATE,scope="state"))
        self.assertIn("unaddressed_prompt", self.errors())

    def test_authority(self):
        self.row["blockers"]=["authority"]
        self.assertIn("split_off_blocked_effect",self.errors())

    def test_trial(self):
        qs = trial.questions()["items"]
        self.assertEqual(len(qs),10)
        out={k:dict(reason="fixture",change_if="fixture",choice=t[2]) for k,t in zip(qs,trial.CASES)}
        self.assertEqual(trial.score(out)["correct"],10)
        out["T5"]["choice"]=1
        self.assertEqual(trial.score(out)["misses"],["T5"])
        del out["T2"]
        with self.assertRaises(ValueError):
            trial.score(out)


if __name__ == "__main__":
    unittest.main()
