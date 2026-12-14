"""Signed ordinary files with deterministic test keys, not installed trust."""
from contextlib import ExitStack
from dataclasses import replace
from hashlib import sha256
from io import FileIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_file_terminal_r1 import TerminalTest, p
from file_authority_snapshot import AuthoritySnapshot, SnapshotSource, object_identity, pack_body, scope_pin
from file_terminal_r1 import Hold

# Node standard crypto Ed25519. These public fixture seeds must never be used
# for anything except local isolation tests. Input is exact synthetic data.
_JS = r"""
const c=require('node:crypto'), fs=require('node:fs');
const x=JSON.parse(fs.readFileSync(0,'utf8')); const b=s=>Buffer.from(s,'hex');
const key=(v,t)=>({key:b(v),format:'der',type:t});
if(x.seed){
 const k=c.createPrivateKey(key('302e020100300506032b657004220420'+x.seed,'pkcs8'));
 const pub=c.createPublicKey(k).export({format:'der',type:'spki'}).subarray(-32);
 process.stdout.write(JSON.stringify([pub.toString('hex'),c.sign(null,b(x.body),k).toString('hex')]));
}else{
 const k=key('302a300506032b6570032100'+x.key,'spki');
 process.stdout.write(JSON.stringify(c.verify(null,b(x.body),k,b(x.sig))));
}
"""


def crypto(**values):
    node=shutil.which("node")
    if not node or not Path(node).is_absolute():
        raise RuntimeError("existing Node.js required")
    env={k:v for k,v in os.environ.items() if not k.upper().startswith("NODE_")}
    reply=subprocess.run([node,"-e",_JS],input=json.dumps(
        {k:v.hex() for k,v in values.items()}).encode("ascii"),stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,env=env,check=True,timeout=10)
    return json.loads(reply.stdout)


class SnapshotTest(unittest.TestCase):
    def setUp(self):
        self.stack=ExitStack()
        self.addCleanup(self.stack.close)
        self.root=Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        signers=TerminalTest()
        signers.setUp()
        self.vars=scope_pin(signers.assembly.enrollment),p(32),p(33),12
        self.times=[10]
        self.verifications=[]
        self.heads=[]
        self.a=self.record(1)
        self.r=self.record(2)

    def record(self,role,*,name=None,begin=8,end=14,wire_scope=None,wrong_signature=False):
        issuer=p(60+role)
        body=pack_body(role,*(self.vars if wire_scope is None else (wire_scope,*self.vars[1:])),
                       begin,end,issuer)
        key,sig=map(bytes.fromhex,crypto(seed=p(90+role),body=body))
        if wrong_signature:
            sig=bytes([sig[0]^1])+sig[1:]
        path=self.root/(name or str(role))
        data=body+sig
        path.write_bytes(data)
        f=self.stack.enter_context(FileIO(path,"rb"))
        return SnapshotSource(f,object_identity(f),issuer,key,sha256(data).digest())

    def clock(self):
        return self.times.pop(0) if len(self.times)>1 else self.times[0]

    def verify(self,body,sig,key):
        self.verifications.append(key)
        return crypto(body=body,sig=sig,key=key)

    def make(self,a=None,r=None):
        x=object.__new__(AuthoritySnapshot)
        signers=TerminalTest()
        signers.setUp()
        authority,revocation=a or self.a,r or self.r
        expected=(*self.vars,authority.digest,revocation.digest)
        x._bind(authority,revocation,*self.vars,signers.cut.terminal,signers.cut.readback,
                self.clock,self.verify,lambda:self.heads.pop(0) if self.heads else expected)
        return x

    def test_both_real_signatures_and_same_cut_reconfirmation(self):
        self.a.stream.seek(3)
        x=self.make()
        self.assertEqual(x.current().fields(),x.admitted_cut.fields())
        self.assertEqual(x.current(),x.admitted_cut)
        self.assertEqual(self.a.stream.tell(),3)
        self.assertEqual(self.verifications,[self.a.key,self.r.key]*2)

    def test_current_composes_existing_terminal_verifier(self):
        signers=TerminalTest()
        signers.setUp()
        # HTTP/SCM and installation are not involved. Current/revocation
        # remains real Ed25519. Terminal-role signing uses real Ed25519 here.
        from file_terminal_r1 import Proof, statement
        seeds=(p(120),p(121))
        keys=[bytes.fromhex(crypto(seed=k,body=b"test-public-key")[0]) for k in seeds]
        x=object.__new__(AuthoritySnapshot)
        roles=[replace(signers.cut.terminal,key=keys[0]),replace(signers.cut.readback,key=keys[1])]
        x._bind(self.a,self.r,*self.vars,*roles,self.clock,self.verify,
                lambda:(*self.vars,self.a.digest,self.r.digest))
        messages=[statement(signers.assembly,x.admitted_cut,i==1) for i in range(2)]
        proofs=[Proof(b,bytes.fromhex(crypto(seed=k,body=b)[1])) for b,k in zip(messages,seeds)]
        class Proofs:
            def terminal(inner): return proofs[0]
            def readback(inner): return proofs[1]
        evidence=x.terminal_verifier(Proofs()).verify_once(signers.assembly)
        self.assertTrue(evidence["r3_e2"])
        with self.assertRaisesRegex(Hold,"PROVIDER_HELD"):
            x.terminal_verifier(Proofs())

    def test_well_signed_wrong_enrollment_scope_rejected(self):
        r=self.record(2,name="wrong-scope",wire_scope=p(45))
        with self.assertRaisesRegex(Hold,"SIGNATURE_OR_SCOPE"):
            self.make(r=r).current()

    def test_bad_signature_with_exact_pinned_hash_rejected(self):
        r=self.record(2,name="wrong-signature",wrong_signature=True)
        with self.assertRaisesRegex(Hold,"SIGNATURE_OR_SCOPE"):
            self.make(r=r).current()

    def test_same_source_rejected_before_io(self):
        with self.assertRaisesRegex(Hold,"NOT_DISTINCT"):
            self.make(r=replace(self.r,object_id=self.a.object_id))
        with self.assertRaisesRegex(Hold,"OBJECT_DRIFT"):
            self.make(r=replace(self.r,object_id=(1,2))).current()
        self.assertEqual(self.verifications,[])

    def test_stale_signed_cut_no_reuse(self):
        r=self.record(2,name="expired",begin=5,end=10)
        x=self.make(r=r)
        with self.assertRaisesRegex(Hold,"WINDOW_UNVERIFIED"):
            x.current()
        with self.assertRaisesRegex(Hold,"PROVIDER_HELD"):
            x.current()

    def test_clock_rollback_no_reuse(self):
        self.times=[10,9]
        x=self.make()
        with self.assertRaisesRegex(Hold,"CLOCK_UNCERTAIN"):
            x.current()
        with self.assertRaisesRegex(Hold,"PROVIDER_HELD"):
            x.current()

    def test_object_digest_replaced_even_if_other_packet_signed(self):
        r=self.record(2,name="replacement",end=16)
        with self.assertRaisesRegex(Hold,"CHECKPOINT_DRIFT"):
            self.make(r=replace(r,digest=self.r.digest)).current()

    def test_atomic_head_replacement_with_old_handles_refused(self):
        good=(*self.vars,self.a.digest,self.r.digest)
        new=(*self.vars,self.a.digest,p(110))
        self.heads=[good,new]
        x=self.make()
        with self.assertRaisesRegex(Hold,"LIVE_HEAD_CHANGED"):
            x.current()
        self.assertEqual(len(self.verifications),2)
        with self.assertRaisesRegex(Hold,"PROVIDER_HELD"):
            x.current()
        self.verifications.clear()
        self.heads=[new]
        with self.assertRaisesRegex(Hold,"LIVE_HEAD_CHANGED"):
            self.make().current()
        self.assertEqual(self.verifications,[])

    def test_missing_terminal_port_is_no_effect(self):
        signers=TerminalTest()
        signers.setUp()
        self.times=[10,11]
        self.heads=[None]
        x=self.make()
        with self.assertRaisesRegex(Hold,"PORT_UNCONFIGURED"):
            x.terminal_verifier(None).verify_once(signers.assembly)
        self.assertEqual(self.verifications,[])
        self.assertEqual(self.times,[10,11])
        self.assertEqual(self.heads,[None])

    def test_terminal_assembly_context_drift_no_source_reads(self):
        signers=TerminalTest()
        signers.setUp()
        for field,value in (("context",p(99)),("attempt",p(97)),("lease",p(98)),
                            ("generation",p(96)),("file_id",b"9"*16)):
            x=self.make()
            verifier=x.terminal_verifier(None)
            other=replace(signers.assembly,enrollment=replace(signers.assembly.enrollment,**{field:value}))
            with self.assertRaisesRegex(Hold,"ENROLLMENT_SCOPE"):
                verifier.verify_once(other)
        self.assertEqual(self.verifications,[])

if __name__=="__main__":
    result=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(SnapshotTest))
    if not result.wasSuccessful() or result.skipped or result.expectedFailures:
        raise SystemExit(1)
    print(json.dumps({"passed":result.testsRun,"scope":"synthetic_only","status":"HOLD_UNCOMMISSIONED",
                      "accepted":False,"protected_provider_bound":False,"retry":False,
                      "ed25519_verified":True}))
