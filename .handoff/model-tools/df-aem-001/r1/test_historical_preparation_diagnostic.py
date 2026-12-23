import hashlib
import json
import os
import subprocess
import unittest
from pathlib import Path

import aem002 as a
import aem002_delta as delta
import strategy as strategy

REF = "75507a82334933123c64f5c279b02cebdcd6aa89"
B = "b" * 40
PATHS = (
    ".handoff/checkpoints/DF6-W09-ORIGINAL-NATIVE-PREPARATION-184R/integration-receipt.json",
    ".handoff/checkpoints/DF6-W11-READER-IDENTITY-PREPARATION-188R/integration-receipt.json",
)
SHA = ("91ec1170e8c7db85d4a6e291acf7885e81197777321ae8f7ae35cf49c232cbbb",
       "08c4ad2725f19e112dd5d2d376b870c82495cf2df3633f1f00602ddd774b52c1")
BLOB = ("741f65402f86f0b6e50255a17c663db9a0bb8b77", "7eb1457654a8049699c51d4410e5f6f54f5857bf")
CURRENT = ".handoff/checkpoints/TEST-CURRENT/integration-receipt.json"
OTHER = ".handoff/checkpoints/OTHER/integration-receipt.json"


def enc(d):
    return json.dumps(d).encode()


class HistoricalPreparationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        mirror = os.environ.get("AEM263_FIXED_MIRROR")
        repo = Path(__file__).resolve().parents[4]
        cls.raw = {}
        for path, sha, blob in zip(PATHS,SHA,BLOB):
            raw = (subprocess.check_output(["git","-C",mirror,"show",REF+":"+path], timeout=15)
                   if mirror else (repo / path).read_bytes())
            if (hashlib.sha256(raw).hexdigest()!=sha or
                    hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()!=blob):
                raise AssertionError("fixed original pin mismatch")
            cls.raw[path]=raw

    def helper(self,path,raw,**kw):
        return delta.historical_preparation_diagnostic(path,REF,raw,**dict({"discovered":True},**kw))

    def test_exact_both_preserve_generic_gate(self):
        for path in PATHS:
            raw=self.raw[path]
            row=self.helper(path,raw)
            self.assertEqual(row["assessment"],"historical_preparation_diagnostic")
            self.assertEqual(row["status"],"HOLD_PREPARATION_ONLY")
            self.assertIsNone(row["task"])
            self.assertEqual(row["candidate_records"],[])
            self.assertEqual(row["sections_present"],[])
            self.assertNotIn("reported_gates",row)
            self.assertFalse(any(row[k] for k in ("execution_authorized","completion_proven","deployment_proven","qualification_proven","acceptance_proven")))
            self.assertEqual(delta.receipt_record(path,REF,json.loads(raw))["assessment"],"task_mismatch_or_missing")

    def test_wrong_path_schema_raw_and_whitespace(self):
        p,q=PATHS
        self.assertIsNone(self.helper(q,self.raw[p]))
        self.assertIsNone(self.helper(OTHER,self.raw[p]))
        self.assertIsNone(self.helper(p,self.raw[p]+b"\n"))
        self.assertIsNone(self.helper(p,self.raw[p][:-1]))
        modified=self.raw[p].replace(b"setup only reached",b"setup only REACHED",1)
        self.assertNotEqual(modified,self.raw[p])
        self.assertIsNone(self.helper(p,modified))
        body=json.loads(self.raw[p]);body["schema"]="forged";self.assertIsNone(self.helper(p,enc(body)))
        body=json.loads(self.raw[p]);body["task_id"]=p.split("/")[-2];self.assertIsNone(self.helper(p,enc(body)))
        body=json.loads(self.raw[p]);body["candidate_commit"]="c"*40;self.assertIsNone(self.helper(p,enc(body)))
        self.assertIsNone(self.helper(p,b"\xef\xbb\xbf"+self.raw[p]))

    def test_not_discovered_or_scoped_current_indexed_paired_pending(self):
        p=PATHS[0]
        for kw in ({"discovered":False},{"expected":p.split("/")[-2]}, {"indexed":True},
                   {"current":{}}, {"scoped":[{}]}, {"paired":True},{"pending":True}):
            with self.subTest(kw=kw):self.assertIsNone(self.helper(p,self.raw[p],**kw))

    def transport(self, *, extra=False, current=CURRENT, pending=(), scoped=False, paired=False, parallel=False):
        task={"task_id":current.split("/")[-2],"receipt":current.removeprefix(".handoff/"),"status":"BOUND"}
        if parallel:
            task["parallel_wait"]={"receipt":PATHS[0].removeprefix(".handoff/"),"task_id":PATHS[0].split("/")[-2]}
        state={"current_task":task,"global_state":{"baseline":{},"w07":{}}}
        nxt={"current_w07_personal":task}
        if scoped:
            state["global_state"]["w07"]["sample"]={"receipt":PATHS[0].removeprefix(".handoff/"),"candidate_commit":"c"*40}
        if paired:
            node={"task_id":PATHS[0].split("/")[-2],"receipt":PATHS[0].removeprefix(".handoff/"),"receipt_sha256":SHA[0],"status":"HOLD"}
            state["latest_sample"]=node; nxt["latest_sample"]=node
        paths=[p for p in PATHS if p not in pending]
        if extra: paths.append(OTHER)
        src={strategy.RAW+REF+"/.handoff/STATE.json":enc(state),
             strategy.RAW+REF+"/.handoff/NEXT_TASK.json":enc(nxt),
             strategy.RAW+REF+"/.handoff/AGENTS.md":b"locators only",
             strategy.RAW+REF+"/"+CURRENT:enc({"task_id":"TEST-CURRENT","status":"BOUND","verification":{"passed":1}}),
             strategy.API+"compare/"+B+"..."+REF:enc({"status":"ahead","merge_base_commit":{"sha":B},"files":[{"filename":p,"status":"added"} for p in paths]})}
        for p,raw in self.raw.items():src[strategy.RAW+REF+"/"+p]=raw
        if extra:src[strategy.RAW+REF+"/"+OTHER]=enc({"schema":"unrecognized","status":"HOLD"})
        def read(url):
            if url in src:return src[url]
            raise FileNotFoundError(url)
        return read

    def test_delta_strategy_both_and_unrelated_conflict(self):
        read=self.transport(extra=True)
        p=strategy.packet(REF,base=B,read=read)
        rows={r["path"]:r for r in p["receipt_records"]}
        for path in PATHS:self.assertEqual(rows[path]["assessment"],"historical_preparation_diagnostic")
        self.assertEqual(rows[OTHER]["assessment"],"task_mismatch_or_missing")
        self.assertEqual(rows[CURRENT]["assessment"],"source_bound_report")
        self.assertIn("receipt_task",p["conflicts"])

    def test_paired_scoped_and_pending_delta_do_not_use_exemption(self):
        p=PATHS[0]
        for kw in ({"current":p},{"parallel":True},{"scoped":True},{"paired":True},{"pending":(p,)}):
            with self.subTest(kw=kw):
                packet=strategy.packet(REF,base=B,read=self.transport(**kw),pending_paths=kw.get("pending",()))
                row=next(r for r in packet["receipt_records"] if r["path"]==p)
                self.assertEqual(row["assessment"],"task_mismatch_or_missing")
                self.assertIn("receipt_task",packet["conflicts"])

    def test_aem002_typed_projection_has_no_body_or_candidate(self):
        packet=a.make_packet(at=REF,base=B,read=self.transport(extra=True),include_governance=False)
        rows={r["path"]:r for r in packet["receipts"]}
        for path in PATHS:
            r=rows[path]
            self.assertEqual(r["assessment"],"historical_preparation_diagnostic")
            self.assertEqual(r["facts"],{})
            self.assertIsNone(r["task"])
            self.assertEqual(r["diagnostic"]["status"],"HOLD_PREPARATION_ONLY")
            self.assertFalse(r["diagnostic"]["execution_authorized"])
            src=next(x for x in packet["read_manifest"] if x["ref"]==REF and x["path"]==path)
            self.assertEqual(src["status"],"fetched")
            self.assertIn("historical_preparation_diagnostic",src["claims"])
        self.assertIn("invalid_receipt:"+OTHER,packet["conflicts"])
        self.assertFalse(packet["execution_authorized"])

if __name__ == "__main__":
    unittest.main()
