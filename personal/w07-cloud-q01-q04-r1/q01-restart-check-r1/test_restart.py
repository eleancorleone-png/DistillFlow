"""python3 -IB test_restart.py R1_DIR R2_DIR STORE_DIR INTAKE_PY JOIN_DIR"""
import json
import sys
import tempfile
import subprocess
import types
import os
from struct import pack
from hashlib import sha256
from pathlib import Path
import cryptography
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import ec

def h(x):
    return sha256(x).digest()

src={}
def load(name,p,pin):
    buf=p.read_bytes()
    src[p.name]=h(buf).hex()
    if pin and src[p.name]!=pin:
        raise ValueError("source drift: "+name)
    mod=types.ModuleType(name)
    sys.modules[name]=mod
    exec(compile(buf,str(p),"exec"),mod.__dict__)
    return mod

a,b,c,d,e=map(Path,sys.argv[1:6])
r1=load("enrollment",a/"enrollment.py","d1687ef0816f10dba9a87b4119a473aed820741a6128b8e5dcb14d852d1821f3")
r2=load("pinned",b/"pinned.py","2bd0ddd0e7ccec881a602c3d58969e3e7c1ee478e4ce5d0018929b166b932269")
i=load("terminal_intake",d,"2389db6d4391bb79a7d97916153e4f0911acb8fe26d6780fe95472d37ae39efa")
s=load("terminal_store",c/"terminal_store.py","9023fa19d6ed302a87edf6b9d9df3cc22bf833490b4a043effb9df19f8c6e4ab")
j=load("join_fixture",e/"join_fixture.py","27fe900561aca0af08f9e336ec28c5219d7f84dee15cea0e61764288ae2e6b45")
r=load("restart",Path(__file__).with_name("restart.py"),None)
src["test_restart.py"]=h(Path(__file__).read_bytes()).hex()


def create(root):
    keys=[ec.generate_private_key(ec.SECP256R1()) for _ in range(3)]
    issuer,ledger,obs=[k.public_key().public_bytes(serialization.Encoding.X962,
                      serialization.PublicFormat.UncompressedPoint) for k in keys]
    cfg=r2.TrustedConfig(r2.PROJECT,issuer,ledger,r2.keyset(r2.PROJECT,issuer,ledger))
    warrant,enroll=b"test-warrant",b"test-enrollment"
    f={k:h(k.encode())[:n] for k,n in r1.WIDTH.items()}
    f.update(observer_point=obs,keyset_id=cfg.keyset_id,attempt=os.urandom(16),nonce=os.urandom(16),
       warrant_record=h(warrant),enrollment_record=h(enroll),generation=4,fence=7,
       until_tick=100,until_qpc=2000,open_generation=4,frequency=10000,mode=2,until=100,uses=1)
    raw=pack("<8s16sQQ32sQI32s",b"Q01END02",f["nonce"],21,25,h(b"example"),23,3,h(b"xyz"))
    ack=b"opaque fixture ACK only, no network"
    bind=s.Binding(f["attempt"],4,cfg.keyset_id,i.Expected(f["nonce"],h(raw),h(ack)))
    (root/"store").mkdir(mode=0o700)
    obj=s.publish(root/"store",bind,raw,ack)
    clocks=((1,10),(2,20),(3,30))
    policy=j.ReceiptPolicy(cfg,tuple(f.items()),bind,obj,os.urandom(32),clocks,
                           tuple(h(bytes([k])) for k in range(5)))
    _,challenge=j.reference(policy)
    msg=r1.DOMAIN+issuer+ledger+r1.projection(f)
    algo=ec.ECDSA(hashes.SHA256())
    req=dict(project=r2.PROJECT,issuer_key=issuer,ledger_key=ledger,status="consumed_here",
        observed=f,prior=clocks[0],before=clocks[1],after=clocks[2],warrant=warrant,enrollment=enroll,
        registration_sig=keys[0].sign(b"registration\0"+msg,algo),
        current_sig=keys[1].sign(b"consumed_here\0"+msg+challenge+r.times(clocks),algo))
    ref,packet,pin=r.freeze(policy,req)
    for name,data in (("ref",ref),("proof",packet)):
        with (root/name).open("xb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
    # Only digest leaves writer on a separate pipe. Neither keys nor policy in parent.
    return pin.hex()


def read(root,name,limit):
    with (root/name).open("rb") as fh:
        return fh.read(limit+1)


def cases(root,other,pin,pin2):
    ref=read(root,"ref",r.REF_LENGTH)
    pkt=read(root,"proof",r.LIMIT)
    ref2=read(other,"ref",r.REF_LENGTH)
    pkt2=read(other,"proof",r.LIMIT)
    outcomes={}
    def test(name,expected,rr=ref,pp=pkt,prior=pin,base=root):
        result=r.restore(base/"store",rr,pp,prior)
        if (result["restart"]!=expected or result["decision"]!="HOLD_NO_LINK" or
            any(x is not False for k,x in result.items() if k not in ("restart","decision"))):
            raise ValueError(name,result)
        outcomes[name]=expected
    yes="FIXTURE_BINDING_ONLY"
    mismatch="REFERENCE_MISMATCH"
    bad="PROOF_BYTES_MISMATCH"
    obj="MISSING_OR_DIFFERENT_OBJECT"
    test("fresh_verifier_after_writer_exit",yes)
    test("separate_valid_bundle",yes,ref2,pkt2,pin2,other)
    test("wrong_store",obj,base=other)
    test("no_pin",mismatch,prior=None)
    test("other_pin",mismatch,prior=pin2)
    test("entire_other_bundle",mismatch,ref2,pkt2,pin,other)
    test("other_proof",bad,pp=pkt2)
    test("truncated_ref",mismatch,ref[:-1])
    test("extended_ref",mismatch,ref+b"x")
    test("truncated_proof",bad,pp=pkt[:-1])
    test("extended_proof",bad,pp=pkt+b"x")
    test("oversize",bad,pp=bytes(r.LIMIT+1))
    test("empty_proof",bad,pp=b"")
    # Deliberately inconsistent test pins: digest match alone does not imply signatures.
    def inconsistent(name,pp,expected):
        rr=ref[:-32]+h(pp)
        test(name,expected,rr,pp,h(rr))
    inconsistent("unparsed_tail",pkt+b"x","PROOF_FORMAT")
    inconsistent("corrupt_signature",pkt[:8+130+r.SIZE+48+4]+b"\0"+pkt[8+130+r.SIZE+48+5:],
                 "INVALID_REGISTRATION_OR_STATE")
    inconsistent("bad_record",pkt[:-1]+b"X","INVALID_REGISTRATION_OR_STATE")
    inconsistent("zero_length",pkt[:8+130+r.SIZE+48]+bytes(4),"PROOF_FORMAT")
    inconsistent("other_keys_rehashed",pkt2,"INVALID_REGISTRATION_OR_STATE")
    test("repeat_readonly",yes)
    return outcomes


def snapshot(base):
    return {str(p.relative_to(base)):(p.stat().st_ino,p.stat().st_mtime_ns,p.stat().st_ctime_ns,
             h(p.read_bytes())) for p in base.rglob("*") if p.is_file()}


def invoke(*args):
    return subprocess.run([sys.executable,"-IB",*sys.argv[:6],*args],
        text=True,capture_output=True,timeout=15,check=True).stdout.strip()


def main():
    with tempfile.TemporaryDirectory() as td1,tempfile.TemporaryDirectory() as td2:
        root,other=Path(td1),Path(td2)
        pins=[invoke("write",p) for p in (td1,td2)]
        before=snapshot(root),snapshot(other)
        outcomes=json.loads(invoke("check",td1,td2,*pins))
        if before!=(snapshot(root),snapshot(other)):
            raise RuntimeError("read mutated files")
        outcomes["no_source_mutations"]="inode_content_mtime_ctime_unchanged"
        # Remove only the test publication in fixture A after the first verifier exits.
        next((root/"store").glob("*.published")).unlink()
        reason=invoke("lost",td1,pins[0])
        if reason!="MISSING_OR_DIFFERENT_OBJECT":
            raise RuntimeError(reason)
        outcomes["lost_publication_after_verifier_exit"]=reason
    return dict(scope="SYNTHETIC_RESTART_READONLY",source_sha256=src,tests_passed=len(outcomes),
     cases=outcomes,python=sys.version.split()[0],cryptography=cryptography.__version__,platform=sys.platform,
     writers_exited=2,fresh_verifier_processes=2,terminal_bytes=116,prior_pins="separate_pipe_parent_memory",
     decision="HOLD_NO_LINK",control="same_linux_uid",actual_authority=False,dispatch=False,retry=False,
     windows="not_run",independent_custody=False,power_failure_tested=False,anti_rollback=False,
     live_consume=False,continuous_handle=False,acceptance=False)


if __name__=="__main__":
    arg=sys.argv[6:]
    if not arg:
        print(json.dumps(main(),sort_keys=True,indent=2))
    elif arg[0]=="write":
        print(create(Path(arg[1])))
    elif arg[0]=="check":
        print(json.dumps(cases(*map(Path,arg[1:3]),*map(bytes.fromhex,arg[3:]))))
    elif arg[0]=="lost":
        root=Path(arg[1])
        print(r.restore(root/"store",read(root,"ref",r.REF_LENGTH),
                        read(root,"proof",r.LIMIT),bytes.fromhex(arg[2]))["restart"])
    else:
        raise ValueError("invalid mode")

