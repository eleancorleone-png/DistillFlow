"""P150: independent read-only post-recovery verification of the P149 bounded smoke.
Never imports the smoke executor, runs candidate code, dispatches tools, or authorizes replay.
"""
import hashlib, json, sqlite3, re, stat
from pathlib import Path
from recover_audit import recover,verify as accounting,decode
FIXTURE="e4f53b9c95c29a32e756c3cb9e453e3e0283a726eb5d6b03f50fc939421412d5"
SYSTEM="0127384eb375cc80b00eb9e03a00d395e288d0693088da572452bbd1cc22b0df"
CONTRACT="83b92dfa37e7ee2c6f4aa702494c40d17f90969a77673e2f3ea734aa4651b73e"
TOOLS="9c1a17589e4a2f473403b9602728642fc47d7c0dc7c0498830d50e08f40568fd"
LABELS=("CREATE_ABSENT","READ_OR_HASH","EDIT_LINE","APPEND_LINE","READ_FINAL","FINAL_STOP")
READ=("storage.py","continuity.py","current_reader.py","read_history.py","test_kit.py","unit.py","integration.py")
EDIT=("v16.py","v16_cli.py","test_v16.py","notes.md")
BASE=b"# P149 unexecuted synthetic placeholder\n"
A=b"DF-P149\nalpha\n"; B=b"DF-P149\nbeta\n"; F=b"DF-P149\nbeta\nomega\n"
RESERVE=216268800
def h(raw):return hashlib.sha256(raw).hexdigest()
def c(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
def need(ok,reason):
    if not ok:raise ValueError("HOLD_"+reason)
def read(path,cap=2*1024*1024):
    f=path.lstat();need(stat.S_ISREG(f.st_mode) and f.st_nlink==1 and f.st_size<=cap,"FILE")
    b=path.read_bytes();need(len(b)==f.st_size,"FILE_LENGTH");return b
def obj(path):return decode(read(path))
def meta(raw):return dict(sha256=h(raw),size=len(raw))
def strict_eq(a,b):return c(a)==c(b)
def expected_receipt(step,name,args):
    def match(n,a):
        need(name==n and strict_eq(args,a),"ACTION")
    if step==1:
        match("create_file",dict(name="notes.md",text=A.decode())); return [[dict(status="REPLACED",**meta(A))]],A
    if step==2:
        readop=dict(op="read",name="notes.md"); hashop=dict(op="hash",name="notes.md")
        need(name=="workspace_batch" and type(args)is dict and set(args)=={"calls"} and args["calls"] in ([readop],[hashop],[readop,hashop],[hashop,readop]),"READ_ACTION")
        out=[dict(text=A.decode(),sha256=h(A)) if row["op"]=="read" else meta(A) for row in args["calls"]]
        return [out],A
    if step==3:
        match("replace_lines",dict(name="notes.md",old_sha256=h(A),start=2,end=2,text="beta\n"));return [[dict(status="REPLACED",**meta(B))]],B
    if step==4:
        match("replace_lines",dict(name="notes.md",old_sha256=h(B),start=3,end=3,text="omega\n"));return [[dict(status="REPLACED",**meta(F))]],F
    match("workspace_batch",dict(calls=[dict(op="read",name="notes.md")]));return [[dict(text=F.decode(),sha256=h(F))]],F
def verify_recovered(root,trigger,run_id,mode):
    # Caller must authenticate the recovered files via recover_and_verify.
    root=Path(root);a=root/"engine/private-audit"
    need(type(run_id)is int and run_id>0 and re.fullmatch("[a-f0-9]{40}",trigger) and mode in ("dummy","paid"),"EXTERNAL_PIN")
    expected={"initial-manifest.json","summary.json","BASELINE-1-source-notes.md"}|{f"{i:03d}-{k}.json" for i in range(1,7) for k in ("request","response")}|{f"{i:03d}-tool-001.json" for i in range(1,6)}
    need({p.name for p in a.iterdir()}==expected,"AUDIT_SET")
    report=obj(root/"report.json");sm=report["smoke"];summary=obj(a/"summary.json")
    need(summary==report["summary"] and summary==dict(status="PASS_TOOL_USE_SMOKE_ONLY",reports=[],attempted_calls=6,formal_quality=False,resume_authorized=False,terminal_reason=None),"SUMMARY")
    generic=accounting(root,trigger,run_id,expected_mode=mode)
    need(generic["attempts"]==6 and generic["cap_units"]==6*RESERVE and generic["known_usage_complete"] is True and generic["lanes"]["BASELINE"]["complete"]==6 and generic["lanes"]["TREATMENT"]["attempts"]==0 and generic["lanes"]["BASELINE"]["metered_truncated"]==0,"ACCOUNTING")
    db=sqlite3.connect((root/"ledger/ledger.sqlite").absolute().as_uri()+"?mode=ro&immutable=1",uri=True)
    try:
        need(db.execute("select count(*) from config").fetchone()[0]==1,"CONFIG")
        rows=db.execute("select a.id,a.lane,a.stage,a.start_ns,r.elapsed_ns,r.status,r.disposition from attempts a join receipts r on a.id=r.id order by a.id").fetchall()
        need(len(rows)==6 and db.execute("select count(*) from receipts").fetchone()[0]==6,"ROW_SET")
        need(all(r[:3]==(i,"BASELINE",1) and r[5:]==("COMPLETE","USABLE") and type(r[3])is int and type(r[4])is int and 0<=r[4] for i,r in enumerate(rows,1)),"ROW_SCOPE")
        need(rows[-1][3]+rows[-1][4]-rows[0][3]<=600_000_000_000 and all(rows[i][3]>=rows[i-1][3]+rows[i-1][4] for i in range(1,6)),"TIME")
    finally:db.close()
    baseline={n:meta(BASE) for n in READ}
    need(obj(a/"initial-manifest.json")==dict(manifest={**{n:"read_only" for n in READ},**{n:"new" for n in EDIT}},hashes={n:h(BASE) for n in READ},contract_sha256=CONTRACT),"INITIAL")
    prev=None;seen=set();phases=[];snapshot=baseline
    for i,label in enumerate(LABELS,1):
        raw=read(a/f"{i:03d}-request.json",65536);q=decode(raw)
        need(set(q)=={"model","thinking","temperature","top_p","max_tokens","stream","messages","tools","tool_choice"} and q["model"]=="deepseek-flash" and q["thinking"]=={"type":"disabled"} and strict_eq(q["temperature"],0) and strict_eq(q["top_p"],1) and q["max_tokens"]==8192 and q["stream"] is False and q["tool_choice"]=="auto" and h(c(q["tools"]))==TOOLS,"REQUEST")
        msgs=q["messages"]
        if prev is None:
            need(type(msgs)is list and len(msgs)==2 and [m["role"] for m in msgs]==["system","user"] and all(set(m)=={"role","content"} and type(m["content"])is str for m in msgs) and [h(m["content"].encode()) for m in msgs]==[SYSTEM,CONTRACT],"ROOT_MESSAGES")
        else:need(strict_eq(msgs,prev),"CONVERSATION")
        e=obj(a/f"{i:03d}-response.json");need(e["model"]=="deepseek-flash" and ((mode=="dummy")== (e["system_fingerprint"]=="dummy-not-provider")) and type(e["choices"])is list and len(e["choices"])==1,"RESPONSE")
        ch=e["choices"][0];m=ch["message"];content=m.get("content")
        need(type(ch.get("index",0))is int and ch.get("index",0)==0 and m["role"]=="assistant" and m.get("reasoning_content") in (None,"") and (content is None or type(content)is str and len(content.encode())<=65536),"ASSISTANT")
        row=dict(phase=label,status="PASS",attempt=i)
        if i==6:
            need(ch["finish_reason"]=="stop" and type(content)is str and bool(content) and m.get("tool_calls") in (None,[]),"FINAL_STOP")
        else:
            need(ch["finish_reason"]=="tool_calls" and type(m.get("tool_calls"))is list and len(m["tool_calls"])==1,"TOOL_COUNT")
            t=m["tool_calls"][0];need(set(t) in ({"id","type","function"},{"id","type","function","index"}) and t["type"]=="function" and type(t.get("index",0))is int and t.get("index",0)==0 and type(t["id"])is str and re.fullmatch("[A-Za-z0-9_.:-]{1,128}",t["id"]) and t["id"] not in seen and set(t["function"])=={"name","arguments"} and type(t["function"]["arguments"])is str,"TOOL_SHAPE")
            seen.add(t["id"]);name=t["function"]["name"];args=decode(t["function"]["arguments"])
            wanted,target=expected_receipt(i,name,args);got=obj(a/f"{i:03d}-tool-001.json")
            need(strict_eq(got,wanted),"TOOL_RECEIPT")
            snapshot={**baseline,"notes.md":meta(target)};row["notes_sha256"]=h(target)
            prev=msgs+[dict(role="assistant",content=content,tool_calls=[{k:t[k] for k in ("id","type","function")}]),dict(role="tool",tool_call_id=t["id"],content=c(got[0]).decode())]
        phases.append(row)
    need(read(a/"BASELINE-1-source-notes.md")==F,"FINAL_BYTES")
    need(strict_eq(sm,dict(status="PASS_TOOL_USE_SMOKE_ONLY",phases=phases,snapshot=snapshot,snapshot_sha256=h(c(snapshot)),notes_exact_final=True,attempted_calls=6,final_message_required=True,model_task_quality=False,nav_calls=0,tests_run=0,resume_authorized=False,transport_attempts=6)),"SMOKE_REPORT")
    need(report["nav"]=={"calls":0} and report["ledger"]["complete"]==6 and report["ledger"]["unknown_or_pending"]==0 and report["ledger"]["metered_truncated"]==0,"REPORT_SCOPE")
    return dict(status="PASS_SAME_OCCURRENCE_SMOKE_INTERNAL_CONSISTENCY_ONLY",occurrence=generic["occurrence"],fixture_sha256=FIXTURE,attempts=6,phase_count=6,final_notes_sha256=h(F),caller_asserted_mode=mode,provider_dispatch_proven=False,actual_billed_cny=None,formal_quality=False,retry_authorized=False)
def recover_and_verify(cipher,dest,key,trigger,run_id,fixture,mode):
    need(fixture==FIXTURE,"FIXTURE_PIN")
    recover(cipher,Path(dest),key,trigger,fixture)
    return verify_recovered(Path(dest),trigger,run_id,mode)
