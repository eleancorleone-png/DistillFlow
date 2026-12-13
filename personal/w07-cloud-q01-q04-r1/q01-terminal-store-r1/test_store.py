"""Run with python3 -IB test_store.py PATH_TO_PINNED_terminal_intake.py; Linux only."""
import os
import sys
import json
import types
import tempfile
from pathlib import Path
from hashlib import sha256
from struct import pack
from unittest.mock import patch


def load(name,path,expected=None):
    data=path.read_bytes()
    if expected and sha256(data).hexdigest()!=expected:
        raise ValueError("source mismatch")
    module=types.ModuleType(name)
    sys.modules[name]=module
    exec(compile(data,str(path),"exec"),module.__dict__)
    return module


def run(source):
    pin="2389db6d4391bb79a7d97916153e4f0911acb8fe26d6780fe95472d37ae39efa"
    intake=load("terminal_intake",source,pin)
    code=Path(__file__).with_name("terminal_store.py")
    db=load("terminal_store",code)
    h=lambda x: sha256(x).digest()
    demo_nonce=h(b"fixture-only-nonce")[:16]
    raw=pack("<8s16sQQ32sQI32s", b"Q01END02",demo_nonce,10,20,h(b"fixture-a"),
             15,1,h(b"fixture-b"))
    ack=b"offline fixture only: opaque synthetic sender ACK"
    b=db.Binding(h(b"fixture-only-attempt")[:16],7,h(b"fixture-only-keyset"),
                 intake.Expected(demo_nonce,h(raw),h(ack)))
    a,t=db.names(b)
    cases={}

    def check(condition,label):
        if not condition or label in cases:
            raise AssertionError(label)
        cases[label]="pass"

    def reject(label,fn,*args):
        try:
            fn(*args)
        except (db.Hold,OSError) as exc:
            cases[label]=str(exc) if type(exc) is db.Hold else "os_errno_"+str(exc.errno)
            return
        raise AssertionError(label)

    def child(label,fn,exitcode):
        pid=os.fork()
        if not pid:
            try:
                fn()
            finally:
                os._exit(100)
        _,status=os.waitpid(pid,0)
        check(os.waitstatus_to_exitcode(status)==exitcode,label)

    with tempfile.TemporaryDirectory() as root:
        reject("no_original",db.readback,root,b)
        reject("nonce_drift",db.publish,root,b._replace(expected=b.expected._replace(
            attempt_nonce=b"x"*16)),raw,ack)
        reject("bad_ack",db.publish,root,b,raw,ack+b"!")
        reject("terminal_mutation",db.publish,root,b,raw[:-1]+bytes([raw[-1]^1]),ack)
        reject("boolean_generation",db.publish,root,b._replace(generation=True),raw,ack)
        check(not os.listdir(root),"no_partial_on_invalid_inputs")
        original=db.publish(root,b,raw,ack)
        check(db.readback(root,b,original)==original,"held_readback")
        child("new_process",lambda:os._exit(0 if db.readback(root,b,original)==original else 1),0)
        reject("duplicate",db.publish,root,b,raw,ack)
        reject("new_generation_same_attempt",db.publish,root,b._replace(generation=8),raw,ack)
        reject("generation",db.readback,root,b._replace(generation=8))
        reject("keyset",db.readback,root,b._replace(keyset_id=h(b"different")))
        reject("attempt",db.readback,root,b._replace(attempt=b"z"*16))
        reject("prior_pin_mismatch",db.readback,root,b,original._replace(inode=original.inode+1))
        check(db.readback(root,b,original)==original,"unchanged_after_rejections")
        target,anchor=Path(root,t),Path(root,a)
        data=target.read_bytes()
        check(data[db.RECORD.size:]==raw+ack,"exact_terminal_then_ack")
        twin=Path(root,"test_twin")
        twin.write_bytes(data)
        twin.chmod(0o400)
        check(twin.stat().st_ino!=original.inode and h(twin.read_bytes())==original.digest,
              "twin_same_digest_distinct_inode")
        os.replace(twin,target)
        reject("one_replaced",db.readback,root,b,original)
        anchor.unlink()
        os.link(target,anchor)
        reject("both_names_replaced_without_prior_pin",db.readback,root,b)
        reject("both_names_replaced_with_prior_pin",db.readback,root,b,original)

    with tempfile.TemporaryDirectory() as root:
        original=db.publish(root,b,raw,ack)
        target=Path(root,t)
        target.unlink()
        reject("publication_missing",db.readback,root,b,original)
        reject("anchor_prevents_republish",db.publish,root,b,raw,ack)
        target.symlink_to(a)
        reject("symbolic_link",db.readback,root,b,original)

    with tempfile.TemporaryDirectory() as root:
        def interrupt_before_link():
            with patch.object(db.os,"link",lambda *args,**kw:os._exit(77)):
                db.publish(root,b,raw,ack)
        child("crash_after_sync_before_link",interrupt_before_link,77)
        check(os.listdir(root)==[a],"reservation_only")
        reject("partial_not_committed",db.readback,root,b)
        reject("partial_no_overwrite",db.publish,root,b,raw,ack)

    with tempfile.TemporaryDirectory() as root:
        def lost_return():
            with patch.object(db,"_verify",lambda *args:os._exit(78)):
                db.publish(root,b,raw,ack)
        child("crash_after_link_and_sync",lost_return,78)
        found=db.readback(root,b)
        check(found.digest==h(Path(root,t).read_bytes()),"read_only_reconciliation")
        reject("lost_return_no_overwrite",db.publish,root,b,raw,ack)

    return dict(scope="LINUX_TEMPORARY_DIRECTORY_FIXTURE_ONLY",tests_passed=len(cases),
                cases=cases,source_commit="44d42bdb4715061fc2e6781b1be38fd371aca6a0",
                intake_path=".handoff/model-tools/q01-terminal-intake-r1/terminal_intake.py",
                intake_sha256=pin,source_sha256={p.name:h(p.read_bytes()).hex() for p in
                                               (code,Path(__file__))},
                decision="HOLD_NO_LINK",authorized=False,dispatch=False,production=False,
                independent_custody=False,power_failure_verified=False,native_windows="not_run",
                attempt_reused_from_history=False,acceptance=False,fixture_cleanup="temporary_roots_removed")


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))

