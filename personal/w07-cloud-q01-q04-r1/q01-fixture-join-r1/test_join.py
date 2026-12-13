"""python -IB test_join.py ENROLL_R1_DIR ENROLL_R2_DIR STORE_DIR TERMINAL_INTAKE_FILE"""
import json
import sys
import types
import struct
import tempfile
from hashlib import sha256
from pathlib import Path
import cryptography
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import ec


def h(x):
    return sha256(x).digest()


def run(r1dir,r2dir,storedir,intakefile):
    files={}
    def load(name,path,pin):
        data=path.read_bytes()
        files[path.name]=h(data).hex()
        if pin and files[path.name]!=pin:
            raise ValueError("source drift "+name)
        mod=types.ModuleType(name)
        sys.modules[name]=mod
        exec(compile(data,str(path),"exec"),mod.__dict__)
        return mod

    r1=load("enrollment",r1dir/"enrollment.py","d1687ef0816f10dba9a87b4119a473aed820741a6128b8e5dcb14d852d1821f3")
    r2=load("pinned",r2dir/"pinned.py","2bd0ddd0e7ccec881a602c3d58969e3e7c1ee478e4ce5d0018929b166b932269")
    intake=load("terminal_intake",intakefile,"2389db6d4391bb79a7d97916153e4f0911acb8fe26d6780fe95472d37ae39efa")
    store=load("terminal_store",storedir/"terminal_store.py","9023fa19d6ed302a87edf6b9d9df3cc22bf833490b4a043effb9df19f8c6e4ab")
    join=load("join_fixture",Path(__file__).with_name("join_fixture.py"),None)
    files["test_join.py"]=h(Path(__file__).read_bytes()).hex()
    keys=[ec.generate_private_key(ec.SECP256R1()) for _ in range(3)]
    issue,ledger,observer=[k.public_key().public_bytes(serialization.Encoding.X962,
        serialization.PublicFormat.UncompressedPoint) for k in keys]
    cfg=r2.TrustedConfig(r2.PROJECT,issue,ledger,r2.keyset(r2.PROJECT,issue,ledger))
    warrant,enroll=b"fixture-only warrant",b"fixture-only enrollment"
    fields={k:h(k.encode())[:n] for k,n in r1.WIDTH.items()}
    fields.update(observer_point=observer,keyset_id=cfg.keyset_id,
        warrant_record=h(warrant),enrollment_record=h(enroll),generation=9,fence=4,
        until_tick=40,until_qpc=400,open_generation=5,frequency=10000,mode=2,until=41,uses=1)
    clocks=((10,100),(20,200),(30,300))
    domains=tuple(h(bytes([i])) for i in range(5))
    cases={}
    def sign(policy,window=clocks):
        # Independent fixture encoding of readback challenge. No actual grant.
        f=dict(policy.reference)
        obj=policy.source
        projection=r1.projection(f)
        challenge=h(b"DF/Q01/FIXTURE-R3/READBACK-ONLY/consumed_here\0"+policy.seed+
            h(projection)+b"".join(policy.binding.expected)+
            struct.pack(">4Q",*obj[:4])+obj.digest+
            b"".join(t.to_bytes(8,"big") for pair in policy.clocks for t in pair)+
            b"".join(policy.domains))
        msg=r1.DOMAIN+issue+ledger+projection
        bracket=b"".join(t.to_bytes(8,"big") for pair in window for t in pair)
        algo=ec.ECDSA(hashes.SHA256())
        return dict(project=r2.PROJECT,issuer_key=issue,ledger_key=ledger,observed=f,
            prior=window[0],before=window[1],after=window[2],status="consumed_here",
            warrant=warrant,enrollment=enroll,registration_sig=keys[0].sign(b"registration\0"+msg,algo),
            current_sig=keys[1].sign(b"consumed_here\0"+msg+challenge+bracket,algo))

    def check(label,why,path,policy,packet):
        out=join.inspect(path,policy,packet)
        if out["join"]!=why or out["decision"]!="HOLD_NO_LINK" or any(
            value is not False for k,value in out.items() if k not in ("join","decision")):
            raise RuntimeError(label,out)
        cases[label]=why

    def fixture(root,raw,ack):
        exp=intake.Expected(fields["nonce"],h(raw),h(ack))
        b=store.Binding(fields["attempt"],fields["generation"],cfg.keyset_id,exp)
        source=store.publish(root,b,raw,ack)
        return join.ReceiptPolicy(cfg,tuple(fields.items()),b,source,h(b"seed"),clocks,domains)

    with tempfile.TemporaryDirectory() as root,tempfile.TemporaryDirectory() as second:
        raw=struct.pack("<8s16sQQ32sQI32s",b"Q01END02",fields["nonce"],10,20,
                        h(b"synthetic"),15,1,h(b"only"))
        ack=b"opaque test bytes; no wire exchange"
        a=fixture(root,raw,ack)
        other=fixture(second,raw,ack)
        proof,swap=sign(a),sign(other)
        good="FIXTURE_BINDING_ONLY"
        bad="INVALID_REGISTRATION_OR_STATE"
        pin="INVALID_OR_MISSING_PINS"
        obj="MISSING_OR_DIFFERENT_OBJECT"
        check("valid_a",good,root,a,proof)
        check("valid_b",good,second,other,swap)
        check("same_bytes_wrong_root",obj,second,a,proof)
        check("other_valid_signed_proof",bad,root,a,swap)
        check("other_valid_current_signature",bad,root,a,dict(proof,current_sig=swap["current_sig"]))
        check("object_pin_removed",pin,root,a._replace(source=None),proof)
        check("common_control", "COMMON_CONTROL",root,a._replace(domains=(domains[0],)*5),proof)
        for i in range(5):
            for j in range(i+1,5):
                mix=list(domains)
                mix[j]=mix[i]
                p=a._replace(domains=tuple(mix))
                check("same_domain_%d_%d"%(i,j),"COMMON_CONTROL",root,p,sign(p))
        for name in ("config","binding","seed","domains","reference","clocks"):
            check("missing_"+name,pin,root,a._replace(**{name:None}),proof)
        for name,value in (("attempt",b"x"*16),("generation",10),("keyset_id",h(b"other"))):
            check(name,pin,root,a._replace(binding=a.binding._replace(**{name:value})),proof)
        for state in ("revoked","reserved","ambiguous","unknown"):
            check("state_"+state,bad,root,a,dict(proof,status=state))
        check("resigned_other_window","CONSUMPTION_WINDOW_MISMATCH",root,a,
              sign(a,((11,101),clocks[1],clocks[2])))
        check("other_warrant",bad,root,a,dict(proof,warrant=b"other"))
        check("other_enrollment",bad,root,a,dict(proof,enrollment=b"other"))
        check("other_fence",bad,root,a,dict(proof,observed=dict(fields,fence=5)))
        check("seed_replaced",bad,root,a._replace(seed=h(b"other")),proof)
        for name in ("terminal_sha256","raw_sender_ack_sha256"):
            wrong=a.binding.expected._replace(**{name:h(b"different")})
            p=a._replace(binding=a.binding._replace(expected=wrong))
            check("changed_"+name,bad,root,p,proof)
            check("resigned_but_file_mismatch_"+name,obj,root,p,sign(p))
        check("after_rejections",good,root,a,proof)
        Path(root,store.names(a.binding)[1]).unlink()
        check("lost_publication",obj,root,a,proof)

    return dict(scope="OFFLINE_SYNTHETIC_READBACK_ONLY",source_sha256=files,
                tests_passed=len(cases),cases=cases,platform=sys.platform,
                python=sys.version.split()[0],cryptography=cryptography.__version__,
                actual_control="same_test_process",actual_independence=False,
                decision="HOLD_NO_LINK",dispatch=False,retry=False,authorization=False,
                independent_custody=False,actual_consumption=False,native_windows="not_run",
                acceptance=False)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))

