"""Isolated ordinary files/fixture roles only. No Win32 DLL or real authority."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import json
import os
import sqlite3
import subprocess
import sys
import tempfile

from file_workflow_r1 import (
    Custody, CurrentQuery, Hold, TrustedCut, finish_current, observe_custody,
    observe_current, prepare_current, provision_empty, publish_once, reconcile_readback,
)

def digest(s): return sha256(s).digest()
def hold(f, tag):
    try: f()
    except Hold as e: assert tag in str(e), str(e)
    else: raise AssertionError(tag)

# Simulates disappearance AFTER effect, BEFORE journal outcome. The worker
# creates no new attempt on exit; recovery uses readback of only this fixture.
def crash_worker(db, object_path):
    raw=b"plain crash boundary"
    fd=os.open(object_path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    st=os.fstat(fd)
    obj=object_id(st)
    intent=binding(raw,obj,2)
    def stopped(_b,b):
        assert os.write(fd,b)==len(b)
        os.fsync(fd)
        os.close(fd)
        os._exit(23)
    publish_once(db,intent,raw,stopped)
    raise AssertionError("worker did not stop")

def object_id(st):
    return digest(f"{st.st_dev}:{st.st_ino}".encode("ascii"))

def binding(raw,obj,n):
    return Custody(digest(f"a{n}".encode()),digest(b"g"),obj,digest(raw),
                   digest(b"fixture-write"),digest(b"fixture-read"))

def independent_fixture_read(p):
    worker = (
        "import os,sys,json,hashlib\n"
        "with open(sys.argv[1],'rb') as f:\n"
        " s=os.fstat(f.fileno()); b=f.read()\n"
        "print(json.dumps(dict(obj=hashlib.sha256(f'{s.st_dev}:{s.st_ino}'.encode()).hexdigest(),data=b.hex())))"
    )
    return json.loads(subprocess.check_output([sys.executable,"-I","-c",worker,str(p)],
                                              timeout=5))

def status_body(q,ordinal=None,allow=True):
    return (b"DFW7FCR1"+bytes([int(allow)])+b"\0"*7+
            q.ticket+q.attempt+q.generation+q.cut.scope+q.challenge+q.cut.epoch+
            (q.cut.ordinal if ordinal is None else ordinal).to_bytes(8,"big")+
            (10).to_bytes(8,"big")+(20).to_bytes(8,"big"))

if __name__=="__main__":
    if len(sys.argv)>1:
        assert sys.argv[1]=="--crash-worker" and len(sys.argv)==4
        crash_worker(sys.argv[2],sys.argv[3])
    ids=lambda s:digest(s.encode("ascii"))
    with tempfile.TemporaryDirectory(prefix="w07-br003-test-") as rd:
        p=Path(rd)
        custody,current=p/"custody.db",p/"current.db"
        provision_empty(custody,"custody")
        provision_empty(current,"current")
        raw=b"ordinary FILE receipt lifecycle fixture"
        ordinary=p/"first.record"
        with ordinary.open("xb",buffering=0) as f:
            b=binding(raw,object_id(os.fstat(f.fileno())),1)
            def plain_sink(expected,data):
                assert expected==b and f.write(data)==len(data)
                os.fsync(f.fileno())
                return 2
            assert publish_once(custody,b,raw,plain_sink)=="FLUSHED_NOT_PUBLISHED"
        independent=independent_fixture_read(ordinary)
        assert bytes.fromhex(independent["obj"])==b.object_pin
        reread=bytes.fromhex(independent["data"])
        hold(lambda:reconcile_readback(custody,b,b.writer,ids("r"),reread),"WRONG_READER")
        hold(lambda:reconcile_readback(custody,b,b.reader,ids("r"),reread+b"!"),"READBACK_BYTES_MISMATCH")
        reconcile_readback(custody,b,b.reader,ids("r"),reread)
        assert observe_custody(custody,b.attempt)==("MATCHED_READBACK",ids("r"))
        not_called=lambda *_: (_ for _ in ()).throw(AssertionError("external call repeated"))
        hold(lambda:publish_once(custody,b,raw,not_called),"ALREADY_RESERVED_NO_RETRY")

        crash_path=p/"crash.record"
        proc=subprocess.run([sys.executable,__file__,"--crash-worker",str(custody),str(crash_path)],
                          check=False,timeout=5)
        assert proc.returncode==23
        c_read=independent_fixture_read(crash_path)
        c_raw=bytes.fromhex(c_read["data"])
        c_binding=binding(c_raw,bytes.fromhex(c_read["obj"]),2)
        assert observe_custody(custody,c_binding.attempt)==("INTENT",None)
        hold(lambda:publish_once(custody,c_binding,c_raw,not_called),"ALREADY_RESERVED_NO_RETRY")
        reconcile_readback(custody,c_binding,c_binding.reader,ids("crash-r"),c_raw)
        assert observe_custody(custody,c_binding.attempt)==("MATCHED_READBACK",ids("crash-r"))

        q=CurrentQuery(ids("c1"),ids("t"),ids("a"),ids("g"),
                       TrustedCut(ids("scope"),ids("epoch"),2**63+10,ids("anchor")))
        prepare_current(current,q)
        hold(lambda:prepare_current(current,q),"CHALLENGE_ALREADY_RESERVED")
        hold(lambda:finish_current(current,q,None,status_body(q),bytes(64),not_called),"NO_EXACT")
        # Higher signed ordinal does not replace a separately trusted exact cut.
        assert finish_current(current,q,q.cut,status_body(q,q.cut.ordinal+1),
                              bytes(64),not_called)=="HOLD_MISMATCH"
        assert observe_current(current,q.challenge)==("HOLD_MISMATCH",None)

        q2=replace(q,challenge=ids("c2"))
        prepare_current(current,q2)
        hold(lambda:prepare_current(current,replace(q2,challenge=ids("c3"),
                 cut=replace(q2.cut,ordinal=q2.cut.ordinal-1))),"EPOCH_ROLLBACK")
        hold(lambda:prepare_current(current,replace(q2,challenge=ids("c3"),
                 cut=replace(q2.cut,anchor=ids("conflict")))),"EPOCH_ROLLBACK")
        assert finish_current(current,q2,q2.cut,status_body(q2,allow=False),bytes(64),
                              lambda *_:5)=="OBSERVED_SIGNED_DENIAL"
        hold(lambda:finish_current(current,q2,q2.cut,status_body(q2),bytes(64),not_called),
             "NOT_PREPARED_NO_RETRY")
        q3=replace(q,challenge=ids("prepared-lost"))
        prepare_current(current,q3)
        assert observe_current(current,q3.challenge)==("PREPARED",None)
        hold(lambda:prepare_current(current,q3),"CHALLENGE_ALREADY_RESERVED")
        q4=replace(q,challenge=ids("later-current"),cut=replace(q.cut,ordinal=q.cut.ordinal+1,anchor=ids("new-head")))
        prepare_current(current,q4)
        hold(lambda:finish_current(current,q3,q3.cut,status_body(q3),bytes(64),not_called),
             "EPOCH_ROLLBACK_OR_EQUIVOCATION")
        assert finish_current(current,q4,q4.cut,status_body(q4),bytes(64),
                              lambda *_:6)=="OBSERVED_ALLOWED_NOT_A_GRANT"
        hold(lambda:observe_current(custody,q.challenge),"WRONG_STORE_ROLE")
        print(json.dumps({"sqlite":sqlite3.sqlite_version,"uid":os.getuid(),
                          "ordinary_write_flush_close_and_separate_open":True,
                          "intent_survives_worker_death_after_write":True,
                          "unknown_intent_never_reissues":True,
                          "exact_current_ordinal_not_greater_than":True,
                          "replay_rollback_conflicting_anchor_denied":True,
                          "scope":"portable workflow only; fixture roles, verifier and IO; no native Windows writer, ETW, protected data, keys, or real authority"},
                         sort_keys=True))
