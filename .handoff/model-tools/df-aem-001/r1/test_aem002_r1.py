"""Root regression for typed evidence, mandatory missing inputs and blind phases."""
import json
import hashlib
from unittest import mock
import unittest
import aem002 as a
import aem002_evidence as e
import test_aem002 as old
from aem002_delta import strict_json

H=old.H
S=a.strategy.RAW+H+"/"
A="history/DF-AGENT-LIFECYCLE-PROMPTS-001.md"
C=".handoff/governance/prompt-generation-policy.md"
V="distillflow/verify.py"
O=".handoff/checkpoints/decisions/owner-run-authorization.json"
LOG=".handoff/checkpoints/T-Q04/linux-sdk-validation.txt"
D=".handoff/checkpoints/T-Q04/next-draft.md"


class Evidence(unittest.TestCase):
    def test_governance_uses_typed_role_not_filename_fragments(self):
        self.assertEqual(e.role_for(A,"governance"),"governance")
        self.assertEqual(e.role_for(C,"governance"),"governance")
        self.assertEqual(e.role_for(".handoff/checkpoints/T/execution-prompt.md","validation"),"execution_prompt")
        self.assertEqual(e.role_for(D,"contract"),"draft")
        self.assertEqual(e.role_for(".handoff/checkpoints/T/strategy-sdk.md","validation"),"validation")

    def test_dedup_preserves_fixed_identity_and_scope(self):
        facts={H+":"+A:"authoritative body", H+":"+C:"authoritative body", H+":"+V:"code"}
        vals,alias=e.unique_originals(facts,{H+":"+A:"governance",H+":"+C:"governance",H+":"+V:"product_source"})
        self.assertEqual(len(vals),2)
        both=next(x for x in alias if len(x["sources"])==2)
        self.assertEqual({r["key"] for r in both["sources"]},{H+":"+A,H+":"+C})

    def test_scoped_missing_classes_are_not_all_global_holds(self):
        r=a.Reads(lambda url: (_ for _ in ()).throw(FileNotFoundError(url)))
        for p,k,level in ((V,"product_implementation","conditional"),(O,"run_authorization","required"),
                          (LOG,"validation_receipt","required"),("older.py","asset_reuse","optional")):
            self.assertIsNone(r.public(H,p,"test",required=level,claim=k))
        r.index(H,D,"author_wants_next",required="deferred",claim="not_read_yet")
        diag=e.diagnose_sources(r.manifest.values())
        self.assertEqual({d["claim"] for d in diag if d["severity"]=="blocking"},
                         {"product_implementation","run_authorization","validation_receipt"})
        self.assertEqual({d["claim"] for d in diag if d["severity"]=="advisory"},{"asset_reuse"})
        self.assertNotIn("not_read_yet",{d["claim"] for d in diag})

    def test_expected_digest_and_malformed_json(self):
        r=a.Reads(lambda url: b'{"a":1,"a":2}' if url.endswith(".json") else b"hello")
        self.assertIsNone(r.public(H,V,"read",role="product_source",required="required",claim="sdk",
                                   expected={"sha256":"0"*64}))
        self.assertIsNone(r.public(H,O,"read",role="owner_decision",required="required",claim="authority"))
        ds=e.diagnose_sources(r.manifest.values())
        self.assertEqual({d["code"] for d in ds},{"evidence_digest_mismatch","invalid_evidence"})
        self.assertEqual({d["severity"] for d in ds},{"conflict"})

    def test_brief_expansion_preserves_indexed_expected_digest(self):
        r=a.Reads(lambda url:b"hello")
        r.index(H,V,"source_pin",role="product_source",required="deferred",expected_digests={"sha256":"0"*64})
        self.assertIsNone(r.public(H,V,"explicit_expansion",required="required",claim="selected_source"))
        self.assertEqual(r.manifest[(H,V)]["status"],"digest_mismatch")


class Packet(unittest.TestCase):
    def setUp(self):
        f=old.TestAem002()
        f.setUp()
        self.f=f
        self.state=json.loads(f.src[S+".handoff/STATE.json"])
        # These role pointers simulate the authority table as parsed by legacy strategy.
        self.f.src[S+A]=b"authoritative original (A/B)"
        self.f.src[S+C]=b"authoritative original (C)"
        decision={"id":"OD-TEST","record":O.removeprefix(".handoff/")}
        self.state["current_task"]["owner_trial_authorization"]=decision
        self.f.src[S+".handoff/STATE.json"]=old.encode(self.state)
        n=json.loads(f.src[S+".handoff/NEXT_TASK.json"])
        n["current_w07_personal"]=self.state["current_task"]
        self.f.src[S+".handoff/NEXT_TASK.json"]=old.encode(n)
        self.f.src[S+old.REC]=old.encode({"task":old.T,"verification":{"log":{"ref":H,"path":LOG}}})

    def collect(self, **options):
        def synthetic_authority(read,ref):
            for path in (A,C):
                read(ref,path)
            return {"checks":[{"severity":"needs_sync","code":"DERIVED_GOVERNANCE_DRIFT","path":".handoff/STATE.json","clause":"F"}],"blocking":False}
        with mock.patch.object(a.strategy,"policy_links",return_value={"A":(H,A),"B":(H,A),"C":(H,C)}):
            with mock.patch.object(a.governance,"audit",side_effect=synthetic_authority):
                return a.make_packet(at=H,base=H,read=self.f.read,**options)

    def test_complete_and_explicit_authority_without_old_prompt(self):
        full=self.collect(mode="full")
        self.assertIn(H+":"+A, full["originals"])
        self.assertIn(H+":"+C, full["originals"])
        self.assertNotIn(old.SENTINEL,json.dumps(full))
        explicit=self.collect(expand=[H+":"+C])
        self.assertIn(H+":"+C,explicit["originals"])
        with self.assertRaises(ValueError):
            self.collect(expand=[H+":"+old.PROMPT])

    def test_actual_missing_decision_and_log_affect_claims_and_governance_drift_visible(self):
        packet=self.collect()
        diagnostics=packet["diagnostics"]
        self.assertEqual({d["path"] for d in diagnostics if d["severity"]=="blocking"},{O,LOG})
        self.assertIn("governance_needs_sync:F",packet["conflicts"])
        self.assertTrue(any(d["severity"]=="needs_sync" for d in diagnostics))
        self.assertEqual(packet["current"]["task_id"],old.T)

    def test_legal_available_decision_and_log_clear_missing(self):
        self.f.src[S+O]=old.encode(dict(id="OD-TEST",owner_trial_authorized=False))
        self.f.src[S+LOG]=b"synthetic fixture"
        packet=self.collect()
        self.assertFalse(any(d["severity"]=="blocking" for d in packet["diagnostics"]))
        self.assertFalse(packet["execution_authorized"])


if __name__=="__main__":
    unittest.main()
