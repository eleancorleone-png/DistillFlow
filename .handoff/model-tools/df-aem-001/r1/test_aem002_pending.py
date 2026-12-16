"""DF-AEM-002-R2: ephemeral archive updates, not real task execution."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import subprocess
import unittest

import aem002 as a
import aem002_refresh as pub
import aem002_pending as pending
import strategy as st

sys.path.insert(0,str(Path(__file__).resolve().parents[3] / "governance/prompt-workflow"))
import check

ORIG, PUB, SUB, AGAIN, TOOL, ROOT = (letter*40 for letter in "abcdef")
WORK = ".handoff/checkpoints/DF-AEM-SAMPLE/"
P = WORK+"integration-receipt.json"
LOG = WORK+"checks.json"
A = ".handoff/checkpoints/A/receipt.json"
S = ".handoff/STATE.json"
N = ".handoff/NEXT_TASK.json"


def encode(obj):
    return json.dumps(obj,sort_keys=True).encode()


class Carry(unittest.TestCase):
    def setUp(self):
        self.states = {}
        self.assess = {"task":"DF-AEM-SAMPLE","work":["source"], "verification":{"passed":3,"report":LOG},
                       "boundary":{"W07_formal_acceptance_delta":0}}
        self.task = {"task_id":"A","receipt":A}
        self.files = {LOG:encode({"cases":[{"passed":True,"checks":{"same_inputs":True}}]}),
                      A:encode({"task":"A","work":["item"]}), P:encode(self.assess),
            ".handoff/AGENTS.md":("\n".join(
                f"| {k} | v2.5 | [doc](https://github.com/{st.nav.REPO}/blob/{ORIG}/{k}.md) | scope |"
                for k in st.STATIC)).encode()}
        self.nav()
        self.states[ORIG] = dict(self.files)
        self.tip = ORIG
        self.diff = [{"filename":P,"status":"added"}]
        self.ancestry = "ahead"
        self.origin = self.packet(ROOT)
        assert self.origin["other_receipts"][0]["assessment"] == "needs_reconciliation"
        # Simulate an actual R1 packet without any R2 projection.
        old = deepcopy(self.origin)
        old.pop("receipt_continuity")
        self.publish(old,PUB)
        self.binding = dict(self.origin["receipt_continuity"]["pending"][0])
        self.binding.pop("ref")

    def nav(self, review=None):
        shared = {"strategy_navigation":{"covered_through":ROOT}}
        if review is not None:
            shared["strategy_navigation"]["reconciled_receipts"] = [review]
        self.files[S]=encode(dict(shared,current_task=self.task,global_state={
            "baseline":{"governance":{"current_clause_C":{"version":"2.5","ref":ORIG,"path":"C.md"}}}}))
        self.files[N]=encode(dict(shared,current_w07_personal=self.task))

    def publish(self,packet,tip):
        self.states[self.tip] = dict(self.files)
        self.files[pub.PHONE] = b"sample"
        self.files[pub.MACHINE] = encode(dict(packet,publication_context={"coverage_commit":packet["head"]}))
        self.files[pub.META] = encode(dict(schema=pub.SCHEMA,coverage_commit=packet["head"],tool_commit=TOOL,
                          payload_sha256={p:pub.digest(self.files[p]) for p in (pub.PHONE,pub.MACHINE)}))
        self.tip = tip
        self.diff = [{"filename":p,"status":"modified"} for p in sorted(pub.MANAGED)]

    def file(self,ref,path):
        try:
            return (self.files if ref==self.tip else self.states[ref])[path]
        except KeyError as e:
            raise FileNotFoundError(path) from e

    def read(self,url):
        if url == st.API+"git/ref/heads/"+st.BRANCH:
            return encode({"object":{"sha":self.tip}})
        if url.startswith(st.API+"compare/"):
            base = url.split("/")[-1].split("...")[0]
            return encode(dict(status=self.ancestry,files=self.diff,merge_base_commit={"sha":base}))
        if url.startswith(st.RAW):
            ref,path = url[len(st.RAW):].split("/",1)
            return self.file(ref,path)
        raise FileNotFoundError(url)

    def packet(self,base=None,live=False):
        return a.make_packet(at=None if live else self.tip,base=base,read=self.read,include_governance=False)

    def test_real_collection_and_repeated_empty_updates(self):
        for index,tip in enumerate((SUB,AGAIN)):
            packet=self.packet(live=True)
            self.assertEqual(packet["conflicts"], [])
            self.assertEqual(packet["other_receipts"][0]["path"],P)
            item,=packet["receipt_continuity"]["pending"]
            self.assertEqual(item,dict(self.binding,ref=self.tip))
            self.assertEqual(packet["current"]["task_id"],"A")
            self.assertFalse(packet["other_receipts"][0]["acceptance_proven"])
            self.assertTrue(pending.publication_preserves(pub.prior(self.file,self.tip),packet,self.file))
            self.publish(packet,tip)

    def test_explicit_narrow_baseline_does_not_skip_pending(self):
        more = WORK+"receipt.json"
        self.files[more] = self.files[P]
        self.diff.append({"filename":more,"status":"added"})
        self.assertEqual({r["path"] for r in self.packet(base=PUB)["other_receipts"]},{P,more})

    def test_original_visible_on_change_move_or_loss(self):
        for operation in ("modified","renamed","removed"):
            with self.subTest(operation=operation):
                if operation=="modified":
                    self.files[P] = encode(dict(self.assess, status="COMPLETED"))
                    self.diff = [dict(filename=P,status=operation)]
                else:
                    self.files.pop(P,None)
                    self.diff = ([dict(filename=P,status=operation)] if operation=="removed" else
                                 [dict(filename="other.json",previous_filename=P,status="renamed")])
                p = self.packet()
                self.assertTrue(p["conflicts"])
                self.assertEqual(pub.status_packet(p,self.tip),"PACKET_BLOCKED")
                self.assertTrue(any(r.get("ref")==ORIG and r.get("path")==P and r.get("status")=="fetched"
                                    for r in p["read_manifest"]))
                self.assertIn(dict(self.binding,ref=ORIG),p["receipt_continuity"]["pending"])

    def test_actual_index_plus_current_task_match_resolves_only_discovery(self):
        task="FR-SAMPLE"
        path=".handoff/checkpoints/FR-SAMPLE/integration-receipt.json"
        self.files[path]=encode({"task":task,"verification":{"passed":3}})
        self.diff.append(dict(filename=path,status="added"))
        self.publish(self.packet(),SUB)
        self.task={"task_id":task,"receipt":path}
        self.nav()
        self.diff.append({"filename":S,"status":"modified"})
        p=self.packet()
        self.assertEqual(p["conflicts"],[])
        self.assertEqual([i["path"] for i in p["receipt_continuity"]["pending"]],[P])
        self.assertTrue(pending.publication_preserves(pub.prior(self.file,self.tip),p,self.file))
        self.assertEqual(p["receipt_continuity"]["reconciled"][0]["basis"],"paired_current_receipt_binding")
        self.assertFalse(p["receipt_records"][0]["acceptance_proven"])
        self.publish(p,AGAIN)
        self.task={"task_id":"A","receipt":A}
        self.nav()
        self.assertEqual([i["path"] for i in self.packet()["other_receipts"]],[P])

    def test_dropped_manifest_cannot_bootstrap_over_managed_packet(self):
        del self.files[pub.META]
        with self.assertRaises(ValueError):
            pub.prior(self.file,self.tip)
        self.assertIn("prior_publication_unverified:receipt_continuity",self.packet(base=PUB)["conflicts"])

    def test_wrong_digest_and_value_only_cannot_release(self):
        for bad in (dict(self.binding,sha256="f"*64),dict(self.binding,status="COMPLETED")):
            self.nav(bad)
            p = self.packet()
            self.assertTrue(p["receipt_continuity"]["pending"])
            self.assertFalse(p["receipt_continuity"]["reconciled"])
        tampered = deepcopy(p)
        tampered.update(other_receipts=[],receipt_records=[p["receipt_records"][0]])
        tampered["receipt_continuity"].update(pending=[],reconciled=[dict(self.binding,ref=PUB,basis="paired_current_receipt_binding")])
        self.assertFalse(pending.publication_preserves(pub.prior(self.file,self.tip),tampered,self.file))

    def test_reviewed_infrastructure_never_promotes_w07(self):
        path=WORK+"independent-review.json"
        self.files[path]=encode(dict(receipt=self.binding, disposition="outside_W07",
                                     independent_verification=dict(verified=True,path=LOG,
                                         sha256=sha256(self.files[LOG]).hexdigest()),
                                     formal_W07_acceptance_delta=0))
        self.nav(dict(self.binding,review=dict(path=path,sha256=sha256(self.files[path]).hexdigest())))
        p=self.packet()
        self.assertEqual(p["receipt_continuity"]["pending"],[])
        self.assertEqual(p["receipt_continuity"]["reconciled"][0]["basis"],"paired_nonproduct_review")
        self.assertTrue(pending.publication_preserves(pub.prior(self.file,self.tip),p,self.file))
        self.assertEqual(p["current"]["task_id"],"A")
        self.assertFalse(p["execution_authorized"])
        self.files[path]+=b" "
        self.assertTrue(self.packet()["receipt_continuity"]["pending"])
        self.assertFalse(pending.publication_preserves(pub.prior(self.file,self.tip),p,self.file))

    def test_rejected_or_unbound_nonproduct_review_remains_pending(self):
        path=WORK+"independent-review.json"
        pin=sha256(self.files[LOG]).hexdigest()
        for proof in ({"verified":False},{"note":"no review was performed"},{"status":"REJECT"},
                      {"verified":True},{"verified":1,"path":LOG,"sha256":pin},
                      {"verified":True,"path":LOG,"sha256":"f"*64},
                      {"verified":True,"path":LOG,"sha256":pin,"status":"REJECT"}):
            self.files[path]=encode(dict(receipt=self.binding,disposition="outside_W07",
                                         independent_verification=proof,formal_W07_acceptance_delta=0))
            self.nav(dict(self.binding,review=dict(path=path,sha256=sha256(self.files[path]).hexdigest())))
            self.assertTrue(self.packet()["receipt_continuity"]["pending"])

    def test_fork_stale_metadata_and_unresolved_workflow_omission(self):
        p=self.packet()
        row=dict(unit="AEM",knowledge="reported",blockers=["technical"],action="wait",
                 acceptance="hold",refs=[PUB+":"+A])
        out=dict(task_id="A",baseline_commit=PUB,review={"status":"proposed"},
                 facts=[dict(status="verified",refs=row["refs"])],decisions=[row],
                 evidence=[dict(ref=PUB,path=A)],next={"status":"wait"},evaluation=None)
        self.assertIn("omitted_receipt",check.check(out,p))
        out["evidence"].append(dict(ref=PUB,path=P))
        self.assertEqual(check.check(out,p),[])
        self.ancestry = "diverged"
        self.assertEqual(self.packet()["delta_status"],"unknown")
        self.files[pub.MACHINE]=b"{}"
        self.assertTrue(self.packet()["conflicts"])
        self.assertEqual(pub.status_packet(self.packet(),self.tip),"PACKET_BLOCKED")

    def r2(self):
        # Real receipt/report bytes; the independent review and navigation are
        # in-memory controls ONLY. Keep the unrelated sample pending as well.
        self.tip = "15766ec9113529ae7b0ecdb64b02ff217c415b76"
        root = ".handoff/checkpoints/DF-AEM-002-R2/"
        receipt, report = root + "integration-receipt.json", root + "replay-results.json"
        repo = Path(__file__).resolve().parents[4]
        for path in (receipt, report):
            data = (repo / path).read_bytes()
            if b"\r\n" in data:  # Windows checkouts may convert LF; use the Git blob.
                data = subprocess.check_output(["git", "show", self.tip + ":" + path], cwd=repo)
            self.files[path] = data
        self.diff.append(dict(filename=receipt, status="added"))
        self.publish(self.packet(), SUB)
        self.old = pub.prior(self.file, SUB)
        self.r2pin = self.old["pending"][receipt]
        self.r2log = report
        self.review_path = root + "simulated-review.json"

    def review_r2(self, old=None, report=None, data=None, **proof):
        old = old or self.r2pin
        report = report or self.r2log
        data = self.files[self.r2log] if data is None else data
        result = dict(verified=True, path=report, sha256=pub.digest(data))
        result.update(proof)
        body = encode(dict(receipt=old, disposition="outside_W07",
                           independent_verification=result, formal_W07_acceptance_delta=0))
        self.files[self.review_path] = body
        self.nav(dict(old, review=dict(path=self.review_path, sha256=pub.digest(body))))
        self.states.setdefault(old["source_ref"], {}).update({old["path"]:self.files[self.r2pin["path"]],
                                                               report:data})
        return pending.nonproduct(old, SUB, json.loads(self.files[S]), json.loads(self.files[N]), self.file)

    def test_pinned_r2_review_resolves_only_its_discovery(self):
        import replay_aem002_r2 as replay
        self.r2()
        trials = json.loads(self.files[self.r2log])["trials"]
        cuts = dict(replay.r1.SLICES, aem002_r1=(replay.R1_COVERED, replay.R1_HEAD, None))
        expected = [(name, mode, base, head) for name, (base, head, _) in cuts.items()
                    for mode in ("brief", "full")]
        expected.append(("r1_live_recollection", "brief", replay.R1_COVERED, replay.R1_HEAD))
        self.assertCountEqual([(r["slice"], r["mode"], r["base"], r["head"]) for r in trials], expected)
        self.assertEqual(sum(len(r["checks"]) for r in trials), 111)
        self.assertEqual(len(self.packet()["receipt_continuity"]["pending"]), 2)
        self.assertTrue(self.review_r2())
        packet = self.packet()
        self.assertEqual([p["path"] for p in packet["receipt_continuity"]["reconciled"]], [self.r2pin["path"]])
        self.assertEqual(list(pending.obligations(packet)), [P])
        self.assertTrue(pending.publication_preserves(self.old, packet, self.file))
        self.assertFalse(packet["execution_authorized"])
        self.assertEqual(packet["current"]["task_id"], "A")
        self.nav()
        self.assertFalse(pending.publication_preserves(self.old, packet, self.file))
        self.review_r2()
        self.files[N] = encode({})
        self.assertFalse(pending.publication_preserves(self.old, packet, self.file))
        self.review_r2()
        self.publish(packet, AGAIN)
        self.assertEqual(list(pending.obligations(self.packet())), [P])
        self.assertEqual(self.packet()["receipt_continuity"]["reconciled"], [])

    def test_r2_rejects_other_bindings_or_modified_results_even_if_repinned(self):
        self.r2()
        for field, value in (("task", "DF-AEM-OTHER"), ("source_ref", TOOL), ("sha256", "0"*64)):
            self.assertFalse(self.review_r2(old=dict(self.r2pin, **{field:value})))
        self.assertFalse(self.review_r2(report=self.r2log.replace("replay-", "other-")))
        self.assertFalse(self.review_r2(sha256="1"*64))
        self.assertFalse(self.review_r2(verified=False))
        for kind in ("missing", "duplicate", "cut", "truthy", "missing_checks", "failed", "total"):
            with self.subTest(kind=kind):
                log = json.loads(self.files[self.r2log])
                runs = log["trials"]
                if kind == "missing": runs.pop()
                if kind == "duplicate": runs[0] = runs[1]
                if kind == "cut": runs[0]["head"] = ROOT
                if kind == "truthy": runs[0]["checks"]["pins_and_task"] = 1
                if kind == "missing_checks": del runs[0]["checks"]
                if kind == "failed": runs[0]["passed"] = False
                if kind == "total": log["assertions"] -= 1
                self.assertFalse(self.review_r2(data=encode(log)))
                self.assertFalse(self.packet()["receipt_continuity"]["reconciled"])

    def test_new_format_needs_explicit_consistent_trial_results(self):
        one = dict(passed=True, checks={"a": True})
        valid = dict(trials=[one], passed=True, assertions=1)
        self.assertTrue(pending._positive_report(valid, False))
        for row in (dict(checks=one["checks"]), dict(one, passed=False), dict(one, checks={}),
                    dict(one, checks={"a":1}), dict(one, checks={"a":False})):
            self.assertFalse(pending._positive_report(dict(valid, trials=[row]), False))
        for change in (dict(cases=[one]), dict(passed=False), dict(assertions=True), dict(assertions=2)):
            self.assertFalse(pending._positive_report(dict(valid, **change), False))
