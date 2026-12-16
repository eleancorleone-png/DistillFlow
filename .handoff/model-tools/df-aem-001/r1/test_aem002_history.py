"""Targeted tests for R1's bounded history graph and legacy candidate manifests."""
import hashlib
import json
import unittest
from urllib.parse import quote

import aem002
import aem002_history as history
import strategy


HEAD = "a" * 40
OLDER = "b" * 40
LATE = "c" * 40
SDK = "d" * 40
CLI = "e" * 40
OTHER = "1" * 40
TREE = "f" * 40
TASK = "TEST-Q03-RT-016"
NOW = ".handoff/checkpoints/"+TASK+"/integration-receipt.json"
PRE = ".handoff/checkpoints/TEST-DIFFERENT-009/integration-receipt.json"
OLDER_SDK = ".handoff/checkpoints/TEST-Q03-RT-010/integration-receipt.json"
OLDER_CLI = ".handoff/checkpoints/TEST-Q03-RT-011/offline-review-integration.json"
OD = ".handoff/checkpoints/TEST-Q03-RT-011/owner-scope-decision.json"
CONTRACT = ".handoff/checkpoints/TEST-SCOPE-009/observed-scope.md"
TEST_SHA = hashlib.sha256(b"source\n").hexdigest()
TEST_BLOB = hashlib.sha1(b"blob 7\0source\n").hexdigest()


def rawurl(ref,path):
    return strategy.RAW + ref + "/" + quote(path, safe="/")


class History(unittest.TestCase):
    def setUp(self):
        self.urls = []
        self.files = {}
        self.task = {"task_id":TASK, "receipt":NOW, "product_commit":SDK, "status":"Q03_RT_PENDING",
                     "offline_reviewer_candidate":{"product_commit":CLI,"receipt":OLDER_CLI},
                     "owner_scope_decision":{"id":"decision-alpha","record":OD}}
        self.state = {"global_state":{"w07":{
            "R10":{"receipt":OLDER_SDK,"state":"Q03_RT_BUILD"},
            "R9":{"receipt":PRE,"state":"Q01_EVIDENCE"},
            "R09":{"receipt":PRE,"state":"Q01_EVIDENCE"},
        }}}
        self.current = {"task":TASK,"work":{"checked_context":["R09 predecessor"]}}
        self.put(HEAD,PRE,{"task":"TEST-DIFFERENT-009","actual_work":{"sibling":"proof"}})
        self.put(HEAD,OLDER_SDK,{"task":"TEST-Q03-RT-010","product":SDK,
                                 "source_files":{"src/sdk.py":{"sha256":TEST_SHA,"git_blob":TEST_BLOB}}})
        self.put(HEAD,OLDER_CLI,{"task":"TEST-Q03-RT-011","offline_reviewer_candidate":{"commit":CLI,
                 "blobs":{"src/run.py":{"git":TEST_BLOB,"sha256":TEST_SHA}}}})
        self.put(HEAD,OD,{"decision_id":"decision-alpha","disposition":"ADOPTED_SCOPE_ONLY",
                         "referenced_proposal":{"commit":OLDER,"path":CONTRACT}})
        self.put(HEAD,CONTRACT,b"scope\n")
        self.put(OLDER,CONTRACT,b"scope\n")
        for pin,p in [(SDK,"src/sdk.py"),(CLI,"src/run.py")]:
            self.files[strategy.API+"git/commits/"+pin] = self.j({"sha":pin,"tree":{"sha":TREE}})
            self.put(pin,p,b"source\n")

    @staticmethod
    def j(value):
        return json.dumps(value).encode()

    def put(self,ref,path,value):
        self.files[rawurl(ref,path)] = value if isinstance(value,bytes) else self.j(value)

    def reader(self,url):
        self.urls.append(url)
        if url not in self.files:
            raise FileNotFoundError(url)
        return self.files[url]

    def collect(self,mode="full"):
        r=aem002.Reads(self.reader)
        h=history.collect_history(HEAD,self.state,self.task,{NOW:self.current},r,mode)
        return h,r

    def test_legacy_aliases_and_typed_scope(self):
        h,r=self.collect()
        self.assertFalse(h["gaps"],h["gaps"])
        self.assertFalse(h["conflicts"],h["conflicts"])
        self.assertEqual({c["ref"] for c in h["candidates"]},{SDK,CLI})
        self.assertTrue(all(c["commit_status"]=="object_verified" for c in h["candidates"]))
        self.assertEqual(set(d["path"] for d in h["receipts"]),{OLDER_SDK,OLDER_CLI,PRE})
        self.assertEqual(r.manifest[(OLDER,CONTRACT)]["role"],"contract")
        self.assertEqual(r.manifest[(SDK,"src/sdk.py")]["expected_digests"]["sha256"],TEST_SHA)
        self.assertEqual(r.manifest[(CLI,"src/run.py")]["status"],"fetched")
        self.assertFalse(any("git/ref" in url for url in self.urls))

    def test_explicit_brief_expand_keeps_digest_pins(self):
        h,r=self.collect("brief")
        key=(SDK,"src/sdk.py")
        self.assertEqual(r.manifest[key]["status"],"indexed_not_read")
        self.assertNotIn(rawurl(*key),self.urls)
        self.put(*key,b"changed bytes\n")
        self.assertIsNone(r.public(*key,"explicit",role="product_source",required="conditional"))
        self.assertEqual(r.manifest[key]["status"],"digest_mismatch")

    def test_mismatched_role_and_future_path_stay_unusable(self):
        self.put(HEAD,OLDER_CLI,{"task":"unrelated","offline_reviewer_candidate":{"commit":OTHER}})
        future=CONTRACT.replace("observed-scope.md","later-scope.md")
        self.put(HEAD,OD,{"decision_id":"decision-alpha","disposition":"ADOPTED_SCOPE_ONLY",
                         "referenced_proposal":{"commit":LATE,"path":future}})
        self.put(LATE,future,b"post-snapshot content\n")
        h,r=self.collect()
        self.assertTrue(any(x.startswith("linked_archive_task_mismatch:") for x in h["conflicts"]))
        self.assertTrue(any(x.startswith("linked_archive_not_visible_at_cutoff:") for x in h["gaps"]))
        self.assertNotIn(rawurl(LATE,future),self.urls)
        self.assertNotIn(OTHER,{c["ref"] for c in h["candidates"]})

    def test_receipt_cycle_and_unrelated_advice_not_followed(self):
        self.put(HEAD,OLDER_CLI,{"task":"TEST-Q03-RT-011","offline_reviewer_candidate":{"commit":CLI,
                 "receipt":OLDER_CLI,"blobs":{"src/run.py":{"git":TEST_BLOB}}}})
        self.current["work"]["recommendation"]="R15"
        ignored=".handoff/checkpoints/OTHER-Q04-015/integration-receipt.json"
        self.state["global_state"]["w07"]["R15"]={"receipt":ignored,"state":"Q04_HOLD"}
        h,r=self.collect()
        self.assertEqual(self.urls.count(rawurl(HEAD,OLDER_CLI)),1)
        self.assertNotIn(rawurl(HEAD,ignored),self.urls)

    def test_bounded_candidate_commit_fallback(self):
        self.put(HEAD,OLDER_SDK,{"task":"TEST-Q03-RT-010","product":SDK})
        self.files[strategy.API+"commits/"+SDK] = self.j({"sha":SDK,"files":[
            {"filename":"src/sdk.py","sha":TEST_BLOB,"status":"modified"},
            {"filename":"fixtures/.env/secret.py","sha":TEST_BLOB,"status":"added"},
            {"filename":"src/deleted.py","sha":TEST_BLOB,"status":"removed"}]})
        h,r=self.collect()
        self.assertIn((SDK,"src/sdk.py"),r.manifest)
        self.assertNotIn(rawurl(SDK,"fixtures/.env/secret.py"),self.urls)
        self.assertNotIn(rawurl(SDK,"src/deleted.py"),self.urls)

    def test_other_lane_receipt_does_not_dump_its_product_sources(self):
        self.put(HEAD,PRE,{"task":"TEST-DIFFERENT-009","product":OTHER,
                           "files":{"src/historical.py":{"git_blob":TEST_BLOB}}})
        self.files[strategy.API+"git/commits/"+OTHER] = self.j({"sha":OTHER,"tree":{"sha":TREE}})
        self.put(OTHER,"src/historical.py",b"source\n")
        h,r=self.collect()
        self.assertTrue(any(x["path"]==PRE for x in h["receipts"]))
        self.assertNotIn(rawurl(OTHER,"src/historical.py"),self.urls)
        self.assertEqual(r.manifest[(OTHER,"src/historical.py")]["status"],"indexed_not_read")
        self.assertEqual(r.public(OTHER,"src/historical.py","explicit",required="conditional"),"source\n")

    def test_state_navigation_does_not_promote_inherited_candidate_source(self):
        self.task["legacy_candidate"]={"product_commit":OTHER}
        self.files[strategy.API+"git/commits/"+OTHER] = self.j({"sha":OTHER,"tree":{"sha":TREE}})
        self.files[strategy.API+"commits/"+OTHER] = self.j({"sha":OTHER,"files":[
            {"filename":"src/historical.py","sha":TEST_BLOB,"status":"modified"}]})
        h,r=self.collect()
        self.assertTrue(any(x["ref"]==OTHER and x["commit_status"]=="object_verified" for x in h["candidates"]))
        self.assertNotIn(strategy.API+"commits/"+OTHER,self.urls)

    def test_missing_candidate_source_keeps_other_claims(self):
        del self.files[rawurl(SDK,"src/sdk.py")]
        h,r=self.collect()
        self.assertTrue(any(x.startswith("linked_product_source_unavailable:") for x in h["gaps"]))
        self.assertEqual(r.manifest[(SDK,"src/sdk.py")]["status"],"unavailable")
        self.assertEqual(r.manifest[(CLI,"src/run.py")]["status"],"fetched")
        self.assertEqual(r.manifest[(OLDER,CONTRACT)]["status"],"fetched")


if __name__ == "__main__":
    unittest.main()
