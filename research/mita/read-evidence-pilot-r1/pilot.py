"""MITA single-read witness pilot. Linux demo only; not OS access control."""
import copy
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

DATA = b"MITA harmless source fixture\n"
START, END = 5, 13
BINDING = {"task":"MITA-READ-PILOT-R1","pair":"pilot",
           "arm":"candidate-demo","attempt":"A1","principal":"demo-reader",
           "object":"fixture.txt","revision":hashlib.sha256(DATA).hexdigest(),
           "range":[START, END],"operation":"read","acl_epoch":1}
def encoded(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":")).encode()
def digest(x):
    return hashlib.sha256(x).hexdigest()
def append(chain, event, **fields):
    body = dict(seq=len(chain)+1,event=event,binding=copy.deepcopy(BINDING),
                prev=chain[-1]["hash"] if chain else None,**fields)
    chain.append({**body,"hash":digest(encoded(body))})
def head(c):
    return {"count":len(c),"hash":c[-1]["hash"]}
def run(p, *, revoke=False, covered=True, observe=True, expected_head=True):
    c=[]
    append(c,"registered")
    append(c,"granted")
    if revoke:
        append(c,"revoked")
    append(c,"first_need")
    if revoke:
        append(c,"denied")
    else:
        append(c,"consumed")
        if observe:
            if p is None:                    # synthetic vectors only
                data=DATA[START:END]; same=True
            else:
                with p.open("rb", buffering=0) as f:
                    before=os.fstat(f.fileno())
                    assert before.st_size == len(DATA)  # fixture staged by harness, not a native revision attestation
                    f.seek(START)
                    data=f.read(END-START)
                    after=os.fstat(f.fileno())
                    same=(before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==(
                        after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)
            append(c,"read_observed",observed_bytes=len(data),sha256=digest(data),
                   same_open_object=same)
    append(c,"terminal",full_window=covered)
    return c, head(c) if expected_head else None
def verify(c, checkpoint):
    if not c or checkpoint is None: return "HOLD_NO_CURRENT_HEAD"
    if head(c) != checkpoint: return "HOLD_HEAD_MISMATCH"
    prev=None
    for i, row in enumerate(c,1):
        body={k:v for k,v in row.items() if k!="hash"}
        if (row["seq"],row["prev"],row["binding"],row["hash"])!=(
            i,prev,BINDING,digest(encoded(body))): return "HOLD_BAD_EVIDENCE"
        prev=row["hash"]
    events=[e["event"] for e in c]
    if events==["registered","granted","revoked","first_need","denied","terminal"]:
        return "DENIED_NO_OBSERVED_READ" if c[-1]["full_window"] else "HOLD_OBSERVATION_GAP"
    if "revoked" in events: return "HOLD_AUTHORITY_ORDER"
    if events.count("consumed")>1: return "HOLD_REPEATED_CONSUMPTION"
    if not c[-1].get("full_window"): return "HOLD_OBSERVATION_GAP"
    if events==["registered","granted","first_need","consumed","terminal"]:
        return "HOLD_UNKNOWN_EFFECT"
    if events!=["registered","granted","first_need","consumed","read_observed","terminal"]:
        return "HOLD_UNBOUND_SEQUENCE"
    row=c[-2]
    if (row["observed_bytes"],row["sha256"],row["same_open_object"])!=(
        END-START,digest(DATA[START:END]),True): return "HOLD_BAD_OBSERVATION"
    return "READ_MATCH"
def main():
    with TemporaryDirectory(prefix="mita-read-") as td:
        p=Path(td)/"fixture.txt"
        p.write_bytes(DATA)
        actual, checkpoint=run(p)
        archive=Path(td)/"evidence.json"
        archive.write_bytes(encoded(actual))
        readback=json.loads(archive.read_bytes())
        assert archive.read_bytes()==encoded(actual)
        assert verify(readback,checkpoint)=="READ_MATCH"
    valid,h=run(None)
    revoked,hr=run(None,revoke=True)
    gap,hg=run(None,covered=False)
    unknown,hu=run(None,observe=False)
    wrong=copy.deepcopy(valid);wrong[-2]["binding"]["attempt"]="A2"
    payload=[]
    for e in valid:
        attrs={k:v for k,v in e.items() if k not in {"seq","event","binding","prev","hash"}}
        if e["event"]=="read_observed": attrs["sha256"]="0"*64
        append(payload,e["event"],**attrs)
    duplicate=[]
    for e in valid:
        attrs={k:v for k,v in e.items() if k not in {"seq","event","binding","prev","hash"}}
        append(duplicate,e["event"],**attrs)
        if e["event"]=="consumed": append(duplicate,"consumed")
    vectors=[
        ("valid",valid,h,"READ_MATCH"),
        ("revoked_before_read",revoked,hr,"DENIED_NO_OBSERVED_READ"),
        ("repeat_consume",duplicate,head(duplicate),"HOLD_REPEATED_CONSUMPTION"),
        ("rollback_to_old_prefix",valid[:2],h,"HOLD_HEAD_MISMATCH"),
        ("checkpoint_unavailable",valid,None,"HOLD_NO_CURRENT_HEAD"),
        ("observation_window_gap",gap,hg,"HOLD_OBSERVATION_GAP"),
        ("effect_unknown_no_retry",unknown,hu,"HOLD_UNKNOWN_EFFECT"),
        ("wrong_attempt",wrong,h,"HOLD_BAD_EVIDENCE"),
        ("wrong_observed_payload",payload,head(payload),"HOLD_BAD_OBSERVATION"),
    ]
    # Both histories expose exactly the same retained input after a common restore.
    # No action is dispatched: expose the limit of the evidence verifier.
    never_changed_view = encoded([valid,h])
    c_after_later_history=revoked
    assert verify(valid,head(c_after_later_history))=='HOLD_HEAD_MISMATCH'
    jointly_restored_view=encoded([valid,h])
    assert head(c_after_later_history)!=h and jointly_restored_view==never_changed_view
    common=verify(*json.loads(jointly_restored_view))
    assert common=='READ_MATCH'
    results=[]
    for name,c,ch,expect in vectors:
        result=verify(c,ch)
        assert result==expect,(name,result,expect)
        results.append({"name":name,"expected":expect,"observed":result,"pass":True})
    print(json.dumps({"task_id":"MITA-READ-PILOT-R1",
                      "environment":os.uname().sysname,
                      "local_actual_io":{"readback":"READ_MATCH","exact_bytes_roundtrip":True,
                                         "chain":actual,"demo_head":checkpoint},
                      "synthetic_results":results,"synthetic_pass":len(results),
                      "common_restore_control":{"independently_retained_head":"HOLD_HEAD_MISMATCH",
                          "jointly_restored_view":"READ_MATCH","inputs_identical":True,
                          "interpretation":"independent trusted head is necessary for this model; READ_MATCH does not show any new operation"},
                      "native_windows":"not_run","independent_control":"not_established",
                      "independent_observation":"not_established","formal_acceptance":False,
                      "limits":"One Linux process, lab fixture, same control domain; hashes are not signatures; supplied checkpoint and synthetic events are model inputs, not trusted external evidence. No OS enforcement or independent observation shown."},
                     ensure_ascii=False,indent=2,sort_keys=True))
if __name__=="__main__":
    main()
