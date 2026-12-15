"""Native Q02/FILE plus scripted provider transport; no external calls."""
from pathlib import Path
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from distillflow import FilePersonal, LocalContext, LocalEntry, LocalVersion, manifest_sha256
from distillflow._ollama import InferenceError, digest, wire
from distillflow.context_evidence import reconcile_context
from distillflow.deepseek import Budget, DeepSeek

RAW="value = '\u4f60'\n".encode()
LABEL="app.py"
TASK="Explain the value."
MARK=RAW.index("\u4f60".encode())


@unittest.skipUnless(os.name=="nt","Windows FILE SDK")
class Evidence(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=Path.cwd(),prefix="c-")
        self.addCleanup(tmp.cleanup)
        p=Path(tmp.name)
        f=FilePersonal.initialize(p/"source.p30db",principal_id="user",project_id="demo")
        file=p/"input.txt"
        file.write_bytes(RAW)
        entries=(LocalEntry(LABEL,LocalVersion.from_delivery(f.deliver(
              f.approve_new(file,length=len(RAW),sha256=digest(RAW))))),)
        pin=f.installation
        self.v=LocalContext.open(f,retained_installation=pin,entries=entries,
                                expected_manifest_sha256=manifest_sha256(pin,entries))
        self.addCleanup(self.v.close)
        self.ledger=p/"campaign.sqlite3"
        self.provider=DeepSeek(budget=Budget.initialize(self.ledger),installation=pin)
        self.sent=[]
        self.lost=False
        self.enterContext(patch("distillflow.deepseek._request",side_effect=self.transport))
        self.enterContext(patch("distillflow.deepseek._key",return_value="fixture-no-credential"))

    def transport(self,path,body=None):
        if path=="/user/balance":
            return wire(dict(is_available=True,balance_infos=[dict(currency="CNY",
                         total_balance="50",granted_balance="0",topped_up_balance="50")]))
        self.assertEqual(path,"/chat/completions")
        self.sent.append(body)
        if self.lost: raise TimeoutError("fixture")
        return wire(dict(object="chat.completion",model="deepseek-flash",id="fixture-001",
                    choices=[dict(index=0,finish_reason="length",message=dict(role="assistant",content="{}"))],
                    usage=dict(prompt_tokens=21,completion_tokens=10,total_tokens=31,prompt_cache_hit_tokens=0,
                               prompt_cache_miss_tokens=21)))

    def approve(self,selection):
        return self.provider.approve_new(self.v,task=TASK,selection=selection,attempt_key="r38-context",
                                         public_data=True,thinking=True,max_tokens=1536)

    def inspect(self,a,s,**changes):
        opts=dict(attempt_id=a.attempt_id,task=TASK,selection=s)
        opts.update(changes)
        return reconcile_context(self.provider,self.v,**opts)

    def test_multibyte_coordinates_overlap_and_no_transport_during_audit(self):
        s=((LABEL,0,len(RAW)),(LABEL,MARK,3))
        a=self.approve(s)
        receipt=self.provider.generate(a)["receipt"]
        before=digest(self.ledger.read_bytes())
        report=self.inspect(a,s,expected_receipt=receipt)
        self.assertTrue(report["complete"])
        self.assertEqual(report["provider_requests"],1)
        self.assertEqual(report["provider_finish"],"length")
        self.assertEqual(report["repeated_logical_bytes_within_request"],3)
        self.assertEqual(report["unselected_sources"],"UNKNOWN")
        self.assertIsNone(report["source_token_allocation"])
        prompt=json.loads(a.payload)["messages"][0]["content"].encode("utf-8")
        for row,ap in zip(report["logical_reads"],s):
            sl=prompt[row["prompt_byte_start"]:row["prompt_byte_end"]]
            self.assertEqual(sl,RAW[ap[1]:ap[1]+ap[2]])
            self.assertEqual(row["piece_sha256"],digest(sl))
        self.assertNotIn(LABEL,json.dumps(report))
        self.assertEqual(self.sent,[a.payload])
        self.assertEqual(before,digest(self.ledger.read_bytes()))

    def test_different_task_selection_or_receipt_cannot_bind(self):
        s=((LABEL,0,len(RAW)),)
        a=self.approve(s)
        r=self.provider.generate(a)["receipt"]
        for args,kwargs in [(s,dict(task=TASK+"?")),(((LABEL,0,len(RAW)-1),),{}),
                            (s,dict(expected_receipt={**r,"model":"wrong"}))]:
            with self.assertRaises(InferenceError):
                self.inspect(a,args,**kwargs)
        self.assertEqual(len(self.sent),1)

    def test_unknown_and_unsent_not_promoted(self):
        s=((LABEL,0,len(RAW)),)
        a=self.approve(s)
        waiting=self.inspect(a,s)
        self.assertEqual(waiting["status"],"APPROVED_NOT_DISPATCHED")
        self.assertIs(waiting["complete"],False)
        self.assertEqual(waiting["provider_requests"],0)
        self.lost=True
        self.provider.generate(a)
        lost=self.inspect(a,s)
        self.assertEqual(lost["status"],"HOLD_UNCERTAIN_SEND")
        self.assertIsNone(lost["provider_requests"])
        self.assertIs(lost["authorized_dispatch"],False)
        self.assertEqual(self.sent,[a.payload])
