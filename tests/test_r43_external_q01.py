"""R43 native Windows OpenSSH with disposable test keys. Not role qualification."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from distillflow._ollama import InferenceError, digest, wire
from distillflow.local_context import LocalContext
from distillflow.r43_external_q01 import (RoleVerifier, Signed, _attempt, _now,
    dispatch_external, prepare_external, reconcile_external)
from distillflow.r42_local_q01 import binding_sha256
from test_local_inference import ART, MODEL, SOURCE, reply
import test_r42_local_q01 as baseline



@unittest.skipUnless(os.name == "nt", "native Windows OpenSSH integration")
class ExternalQ01(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory(dir=Path.cwd(), prefix="test-q01-roles-")
        cls.addClassCleanup(t.cleanup)
        cls.keys = Path(t.name)
        cls.exe = Path(os.environ["SystemRoot"])/"System32"/"OpenSSH"/"ssh-keygen.exe"
        if not cls.exe.is_file():
            raise unittest.SkipTest("system OpenSSH not provisioned")
        cls.keys_hash = digest(cls.exe.read_bytes())
        for role in ("authority","observer"):
            subprocess.run([str(cls.exe), "-q", "-t","ed25519","-N","","-f",str(cls.keys/role)],
                           stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5,check=True)
        cls.pub = {role:" ".join((cls.keys/(role+".pub")).read_text().split()[:2])
                   for role in ("authority","observer")}

    def setUp(self):
        baseline.Q01Product.setUp(self)
        self.verified = RoleVerifier(authority_key=self.pub["authority"],observer_key=self.pub["observer"],
            verifier_sha256=self.keys_hash,deployment_sha256="a"*64)
        self.role_calls = []
    def sign(self,row,role,*,key_role=None):
        with tempfile.TemporaryDirectory(dir=self.keys,prefix="sign-") as d:
            file=Path(d)/"message"
            raw=wire(row)
            file.write_bytes(raw)
            subprocess.run([str(self.exe),"-Y","sign","-f",str(self.keys/(key_role or role)),
                          "-n","distillflow-q01-"+role+"-v1",str(file)],
                           stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5,check=True)
            return Signed(raw,file.with_suffix(".sig").read_bytes())

    def exchange(self, challenge, *, deny=None):
        c=json.loads(challenge)
        self.role_calls.append(c["operation"])
        issued=_now()
        return self.sign(dict(profile="Q01-EXTERNAL-DECISION/1",challenge=c,issued_ms=issued,
             expires_ms=issued+20000, decision="DENY" if deny==c["operation"] else "ALLOW"),"authority")

    def prepare(self, exchange=None):
        return prepare_external(self.provider,verifier=self.verified,exchange=exchange or self.exchange,
            authority=self.auth,scope=self.s,files=self.f,entries=self.entries,manifest=self.m,
            selection=(("main.py",0,len(SOURCE)),),task="Public fixture",model=MODEL,
            artifact_sha256=ART,port=self.stub.server_port,event="c"*32,
            campaign_path=self.path,campaign_file_id_sha256=self.pin,timeout=12)

    def ready(self, p, *, key_role=None, expired=False):
        issued=_now()-(25000 if expired else 0)
        return self.sign(dict(_attempt(p.binding),profile="Q01-EXTERNAL-RECEIVER-READY/1",
             deployment=self.verified.deployment_sha256,issued_ms=issued,expires_ms=issued+20000),
             "observer",key_role=key_role)

    def go(self,p,ready,*,exchange=None):
        return dispatch_external(self.provider,p,verifier=self.verified,exchange=exchange or self.exchange,
            ready=ready,authority=self.auth,scope=self.s,campaign_path=self.path,
            expected_request_sha256=p.binding.request_sha256)

    def custody(self,p,proof,capture,*,event=None):
        return self.sign(dict(dict(_attempt(p.binding),profile="Q01-EXTERNAL-CUSTODY/1",
            deployment=self.verified.deployment_sha256,capture_sha256=digest(capture),
            response_sha256=digest(wire(reply())),grant_sha256=digest(proof.decision.raw),
            ready_sha256=digest(proof.ready.raw),received_ms=_now()),
            **({"event":event} if event else {})),"observer")

    def recycle(self,p,proof,custody,capture,*,exchange=None):
        return reconcile_external(self.provider,p.binding,verifier=self.verified,
            exchange=exchange or self.exchange,send_proof=proof,custody=custody,
            expected_custody_sha256=digest(custody.raw),authority=self.auth,scope=self.s,
            campaign_path=self.path,capture=capture,observed_body=self.stub.sent[-1],
            observed_result=wire(reply()),capture_sha256=digest(capture),
            expected_binding_sha256=binding_sha256(p.binding))

    def test_native_signatures_same_occurrence_and_readback_revoke(self):
        p=self.prepare()
        self.assertEqual(self.role_calls,["PREPARE"])
        self.assertFalse(self.stub.calls)
        with self.assertRaisesRegex(InferenceError,"Q01_EXTERNAL_PROFILE"):
            self.go(p.local_prepared,self.ready(p))
        def live(challenge):
            self.assertEqual([x[1] for x in self.stub.calls],["/api/tags","/api/show"])
            self.assertEqual(self.provider.reconcile(p.binding.attempt_id)["status"],"UNKNOWN")
            return self.exchange(challenge)
        r,proof=self.go(p,self.ready(p),exchange=live)
        self.assertEqual(r["receipt"]["status"],"COMPLETE",r["receipt"])
        raw=baseline.Q01Product.capture(self,p)
        signed=self.custody(p,proof,raw)
        result=self.recycle(p,proof,signed,raw)
        self.assertEqual(result["status"],"DETACHED_ROLE_PROOFS_BOUND_NOT_QUALIFIED",result)
        self.assertFalse(result["personal_gate_accepted"])
        self.assertEqual(self.recycle(p,proof,signed,raw,exchange=lambda q:self.exchange(q,deny="READBACK"))["reason"],
                         "Q01_EXTERNAL_DENIED")
        wrong=self.custody(p,proof,raw,event="a"*32)
        self.assertEqual(self.recycle(p,proof,wrong,raw)["reason"],"Q01_EXTERNAL_CUSTODY")
        self.auth.revoke()
        calls = self.role_calls[:]
        self.assertEqual(self.recycle(p,proof,signed,raw)["reason"],"Q01_READ_NOT_AUTHORIZED")
        with self.assertRaisesRegex(InferenceError,"Q01_READ_NOT_AUTHORIZED"):
            self.prepare()
        self.assertEqual(self.role_calls,calls)
        self.assertEqual(len(self.stub.sent),1)

    def test_external_revocation_after_preflight_sends_zero_and_never_retries(self):
        p=self.prepare()
        r,proof=self.go(p,self.ready(p),exchange=lambda q:self.exchange(q,deny="SEND"))
        self.assertEqual(r["receipt"]["status"],"UNKNOWN")
        self.assertIsNone(proof)
        self.assertFalse(self.stub.sent)
        with self.assertRaises(InferenceError):
            self.go(p,self.ready(p))
        self.assertFalse(self.stub.sent)

    def test_wrong_role_and_stale_ready_are_refused(self):
        p=self.prepare()
        r,_=self.go(p,self.ready(p,key_role="authority"))
        self.assertEqual(r["receipt"]["status"],"UNKNOWN")
        p2=self.prepare()
        r2,_=self.go(p2,self.ready(p2,expired=True))
        self.assertEqual(r2["receipt"]["status"],"UNKNOWN")
        self.assertFalse(self.stub.sent)
        self.assertNotIn("SEND",self.role_calls)

    def test_reused_signed_challenge_precedes_all_source_reads(self):
        cache=[]
        def reply(challenge):
            if not cache: cache.append(self.exchange(challenge))
            return cache[0]
        self.prepare(reply)
        with patch.object(LocalContext,"open",side_effect=AssertionError("source opened")):
            with self.assertRaisesRegex(InferenceError,"Q01_EXTERNAL_CHALLENGE"):
                self.prepare(reply)
        self.assertFalse(self.stub.calls)

    def test_two_labels_cannot_be_one_signing_key(self):
        with self.assertRaisesRegex(InferenceError,"Q01_EXTERNAL_ROOTS"):
            RoleVerifier(authority_key=self.pub["authority"],observer_key=self.pub["authority"],
                         verifier_sha256=self.keys_hash,deployment_sha256="a"*64)