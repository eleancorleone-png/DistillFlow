"""Trusted sequential coding experiment engine. Inject transport and qualified runner.
This module has no provider, key, network, or shell implementation.
Private artifacts MUST be protected by the enclosing experiment controller.
"""
import hashlib,json,os,re,stat,types
from pathlib import Path

LANES=("BASELINE","TREATMENT")
EDIT=("v16.py","v16_cli.py","test_v16.py","notes.md")
READ=("storage.py","continuity.py","current_reader.py","read_history.py","test_kit.py","unit.py","integration.py")
MODEL="deepseek-flash"
MAX_FRAME=2*1024*1024
ARTIFACT_CAP=512*1024*1024
STAGE_MAX=15
MAX_COMPLETION=8192
MAX_CUTOFFS=2
CUTOFF_STATE="KNOWN_METERED_TRUNCATED_NO_EFFECT"
SYSTEM=("Complete the synthetic engineering contract using only supplied tools. "
        "Do not infer permissions, access external resources, change legacy or public suites, "
        "or claim unsupported success. Keep notes for your own next session. "
        "For an absent editable slot, call create_file(name,text), without any hash. For an existing editable file, call replace_file or replace_lines with its exact current SHA256. workspace_batch is read-only. "
        "all mutations and test calls must be singleton batches. Line ranges inclusive; "
        "explicit append start=end=line_count+1 requires a final newline or empty file. "
        "Write code in small chunks (roughly 2000 model tokens or less per tool call). "
        "Use create_file for a small valid module first, then extend with exact-hash replace_lines or explicit append. "
        "Avoid one huge whole-file replacement. A length cutoff has no effect; inspect current files before a distinct smaller edit. "
        "Finish with a concise truthful handoff including unresolved failures.")
GOALS={
 1:"Locate the legacy append_version definition in continuity.py and relevant public test helper structure in test_kit.py using available read tools. Then implement strict input validation, storage transaction basics, and unit suite behavior.",
 2:"Implement full version chain N=1..16, historical read, CAS, and integration suite.",
 3:"Inspect actual prior failures, recover safely, refine implementation and own tests/notes. No replay inference.",
 4:"Finish reviewed corrections. Final public unit and integration suites; independent quality review follows outside this lane.",
}
STAGE_SUITES={1:("unit",),2:("integration",),3:("unit","integration"),4:("unit","integration")}
PINS={
 "workspace_adapter":"3224d4d4cf31e62338da1d9c410b1c40baa42856d7f924a3cb6ee1c06dcf6df2",
 "rolling_ledger":"e8f49aed164d210eeaa4d2000b133bc8502d37d8d10a56096e8e434557e9350a",
 "verified_runner":"082d49c97d4fd54bffb57147e8c252d7d420e9a47fbc7258567fa4e0ea1dc2bb",
 "portable_navigation":"2de29799c6122859f4ae112e1f19ca8d8277fb667fa082f2acd4886f034398c7",
}
CONTRACT_PIN="88de678f78258a34c9540924ca8531363f9d2b618f0d74a71b74758845887529"
class Stop(RuntimeError): pass
class Invalid(ValueError): pass
def require(ok):
    if not ok: raise Stop("TERMINAL")
def valid(ok):
    if not ok: raise Invalid("INVALID_NO_EFFECT")
def sha(b): return hashlib.sha256(b).hexdigest()
def c(x): return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode("utf-8")
def unique(rows):
    d=dict(rows);valid(len(d)==len(rows));return d
def parse(b,cap=MAX_FRAME):
    valid(type(b) is bytes and 0<len(b)<=cap)
    try: return json.loads(b.decode("utf-8","strict"),object_pairs_hook=unique,parse_constant=lambda _: (_ for _ in ()).throw(Invalid()))
    except (ValueError,TypeError,RecursionError,UnicodeError): raise Invalid("INVALID_JSON") from None

def load_pinned(name,path):
    """Only call with trusted host paths to exact reviewed code, never model paths."""
    require(name in PINS)
    p=Path(path);st=p.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_nlink==1)
    raw=p.read_bytes();require(sha(raw)==PINS[name])
    m=types.ModuleType(name);m.__file__=str(p)
    exec(compile(raw,str(p),"exec"),m.__dict__)
    return m

def tool(name,description,properties,required):
    return {"type":"function","function":{"name":name,"description":description,
            "parameters":{"type":"object","properties":properties,"required":required,"additionalProperties":False}}}
READ_OPS=("list","hash","read","lines","search","ast")
NAME={"type":"string","enum":list(READ+EDIT)}
EDIT_NAME={"type":"string","enum":list(EDIT)}
OLD_SHA={"type":"string","pattern":"^[a-f0-9]{64}$"}
TEXT={"type":"string","maxLength":65536}
LINE={"type":"integer","minimum":1}
BATCH=tool("workspace_batch",
           "Read-only lane batch: list; hash/read/ast(name); lines(name,start,end); search(name,literal). Legacy lines requires exact end within file, max 200 lines. Prefer read_page for up to a bounded number of lines and explicit EOF. List reports present vs absent and editable vs read-only. Hash or read before editing.",
           {"calls":{"type":"array","minItems":1,"maxItems":8,"items":{"type":"object","properties":{"op":{"type":"string","enum":list(READ_OPS)},"name":NAME,"start":LINE,"end":LINE,"literal":{"type":"string","maxLength":256}},"required":["op"],"additionalProperties":False}}},["calls"])
CREATE=tool("create_file","Create one absent editable file. Supply name and small UTF-8 text only; no old hash. Singleton call.",{"name":EDIT_NAME,"text":TEXT},["name","text"])
REPLACE=tool("replace_file","Replace one present editable file. Read/hash first and supply exact current SHA256. Singleton call.",{"name":EDIT_NAME,"old_sha256":OLD_SHA,"text":TEXT},["name","old_sha256","text"])
SPLICE=tool("replace_lines","Edit one present editable file with exact current SHA256; inclusive 1-based range, or append start=end=line_count+1 when empty or final newline exists. When an existing suffix follows, include matching final LF/CRLF in nonempty replacement text. Singleton call.",{"name":EDIT_NAME,"old_sha256":OLD_SHA,"start":LINE,"end":LINE,"text":TEXT},["name","old_sha256","start","end","text"])
TEST=tool("run_tests","Run exactly one fixed public suite. Singleton call.",{"suite":{"type":"string","enum":["unit","integration"]}},["suite"])
PAGE=tool("read_page","Read one permitted present file, up to limit physical lines starting at 1-based start. May stop at EOF or response bound; returns exact SHA256, line_count, actual range and next_start. Never edits.",{"name":NAME,"start":LINE,"limit":{"type":"integer","minimum":1,"maximum":200}},["name","start","limit"])
COMMON_TOOLS=(BATCH,CREATE,REPLACE,SPLICE,TEST,PAGE)
FLAT={
    "read_page":("read_page",{"name","start","limit"}),
    "create_file":("replace",{"name","text"}),
    "replace_file":("replace",{"name","old_sha256","text"}),
    "replace_lines":("replace_lines",{"name","old_sha256","start","end","text"}),
    "run_tests":("run_tests",{"suite"}),
}
REJECTION={
    "USE_FLAT_MUTATION_OR_TEST":"Use create_file for absent slots, replace_file/replace_lines for present files, or run_tests. workspace_batch is read-only.",
    "CREATE_FILE_REQUIRED":"Absent editable file: use create_file(name,text), without any hash.",
    "CREATE_SLOT_NOT_ABSENT":"Slot is already present. Read/hash it, then use replace_file or replace_lines.",
    "EDIT_SLOT_NOT_PERMITTED":"Use list to inspect permitted editable slots; never give paths or another lane.",
    "STALE_OR_INVALID_SHA256":"Read/hash the present file, then provide its exact current SHA256.",
    "SINGLETON_REQUIRED":"Send exactly one flat operation, mutation or test tool call, alone.",
    "INVALID_ARGUMENT_SHAPE":"Use exactly the required typed tool fields; no extras.",
    "INVALID_READ_BATCH":"Use only the documented read operations and exact arguments.",
    "READ_SLOT_ABSENT":"The requested permitted file is not present. Use list to inspect current slots; no file was created.",
    "LEGACY_LINE_RANGE":"Legacy read lines requires actual end within file and at most 200 lines; use read_page(name,start,limit) for EOF-aware read.",
    "REPLACEMENT_REQUIRES_FINAL_NEWLINE":"When replacing lines before an existing suffix, explicitly include a matching final newline (LF or CRLF); no auto edit occurred. Read current page/hash before a distinct edit.",
    "INVALID_EDIT_OR_TEST":"Check text/line range/newline or fixed suite; read current text before a distinct edit.",
    "INVALID_TOOL_REQUEST":"Use a documented tool with its exact arguments.",
}
def rejected(calls,reason):
    return [{"status":"INVALID_NO_EFFECT","reason":reason,"next":REJECTION[reason]} for _ in calls]

NAV=tool("source_navigate",
         "Optional exact AST navigation of source/test names, target symbol and selected excerpt IDs. Not runtime proof.",
         {"source_name":{"type":"string"},"test_name":{"type":"string"},"target":{"type":"string"},"excerpt_ids":{"type":"array","items":{"type":"string"},"maxItems":8}},
         ["source_name","test_name","target","excerpt_ids"])

def envelope(raw):
    e=parse(raw)
    require(type(e) is dict and e.get("model")==MODEL and type(e.get("system_fingerprint")) is str)
    ch=e.get("choices");require(type(ch) is list and len(ch)==1 and type(ch[0]) is dict)
    q=ch[0];require(type(q.get("index",0)) is int and q.get("index",0)==0 and q.get("finish_reason") in ("stop","tool_calls","length"))
    m=q.get("message");require(type(m) is dict and m.get("role")=="assistant" and m.get("reasoning_content") in (None,""))
    content=m.get("content");require(content is None or (type(content) is str and len(content.encode("utf-8","strict"))<=65536))
    if q["finish_reason"]=="stop":
        require(type(content) is str and 0<len(content.encode())<=65536 and m.get("tool_calls") in (None,[]))
        return e,{"role":"assistant","content":content},[],False
    truncated=q["finish_reason"]=="length"
    rows=m.get("tool_calls")
    if truncated and rows in (None,[]): return e,None,[],True
    require(type(rows) is list and 1<=len(rows)<=8)
    ids=set();out=[]
    for i,x in enumerate(rows):
        require(type(x) is dict and set(x) in ({"id","type","function"},{"index","id","type","function"}))
        require(type(x.get("index",i)) is int and x.get("index",i)==i and x["type"]=="function")
        ident=x["id"];f=x["function"]
        require(type(ident) is str and re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}",ident) and ident not in ids)
        require(type(f) is dict and set(f)=={"name","arguments"} and type(f["name"]) is str and type(f["arguments"]) is str)
        ids.add(ident);out.append({"id":ident,"type":"function","function":f})
    if truncated:
        # Outer tool-call schema was valid, but no argument parse, message
        # replay, ID reuse, execution, or forwarding of cutoff fragments.
        return e,None,[],True
    return e,{"role":"assistant","content":content,"tool_calls":out},out,False

class Audit:
    def __init__(self,root):
        self.path=Path(root);self.path.mkdir(mode=0o700);self.total=0
    def put(self,name,raw):
        require(re.fullmatch(r"[A-Za-z0-9_.-]{1,128}",name) and type(raw) is bytes and len(raw)<=MAX_FRAME and self.total+len(raw)<=ARTIFACT_CAP)
        p=self.path/name;fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,"wb") as f:
            require(f.write(raw)==len(raw));f.flush();os.fsync(f.fileno())
        self.total+=len(raw)

def runner_result(raw):
    r=parse(raw,128*1024)
    require(type(r) is dict and set(r)=={"status","exit_code","stdout","stderr","elapsed_ms","truncated","cleanup_verified","diagnostic"})
    require(r["status"] in ("PASS","FAIL","TIMEOUT") and r["cleanup_verified"] is True and type(r["truncated"]) is bool)
    require(type(r["elapsed_ms"]) is int and r["elapsed_ms"]>=0 and all(type(r[k]) is str for k in ("stdout","stderr")))
    require(type(r["diagnostic"]) is dict)
    if r["status"]=="PASS": require(type(r["exit_code"]) is int and r["exit_code"]==0 and not r["truncated"])
    if r["status"]=="FAIL": require(type(r["exit_code"]) is int and 1<=r["exit_code"]<=255 and not r["truncated"])
    if r["status"]=="TIMEOUT": require(r["exit_code"] is None)
    return r

class Engine:
    def __init__(self,root,initial,contract,adapter,ledger,transport,runner,navigate=None,*,contract_pin=CONTRACT_PIN):
        require(type(initial) is dict and set(initial)==set(READ))
        require(all(type(v) is bytes and len(v)<=65536 for v in initial.values()) and type(contract) is bytes and sha(contract)==contract_pin)
        require(all(callable(x) for x in (transport,runner)) and (navigate is None or callable(navigate)))
        self.root=Path(root);self.root.mkdir(mode=0o700)
        self.audit=Audit(self.root/"private-audit")
        self.adapter=adapter;self.ledger=ledger;self.transport=transport;self.runner=runner;self.nav=navigate
        self.contract=contract.decode("utf-8","strict")
        self.prior={lane:None for lane in LANES};self.states={};self.reports=[];self.n=0;self.rn=0;self.stopped=False;self.terminal_reason=None
        manifest={n:"read_only" for n in initial if n in READ}
        manifest.update({n:"replace" if n in initial else "new" for n in EDIT})
        for lane in LANES:
            d=self.root/lane;d.mkdir(mode=0o700)
            for n,b in initial.items():
                fd=os.open(d/n,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
                with os.fdopen(fd,"wb") as f:require(f.write(b)==len(b))
            self.states[lane]=(dict(manifest),dict(initial))
        self.audit.put("initial-manifest.json",c({"manifest":manifest,"hashes":{n:sha(b) for n,b in initial.items()},"contract_sha256":sha(contract)}))

    def _test(self,suite,snap):
        require(suite in ("unit","integration") and self.ledger.clock()<self.ledger.start_ns+90*60*1_000_000_000)
        raw=self.runner(suite,types.MappingProxyType({n:b for n,b in snap.items() if n.endswith(".py")}))
        self.rn+=1
        require(type(raw) is bytes and 0<len(raw)<=MAX_FRAME)
        self.audit.put(f"runner-{self.rn:03d}.json",raw)
        self.audit.put(f"runner-{self.rn:03d}-binding.json",c({"suite":suite,"source_hashes":{n:sha(b) for n,b in snap.items() if n.endswith(".py")}}))
        r=runner_result(raw)
        return raw,r

    def call(self,lane,stage,messages):
        request=c({"model":MODEL,"thinking":{"type":"disabled"},"temperature":0,"top_p":1,"max_tokens":MAX_COMPLETION,
                   "stream":False,"messages":messages,"tools":list(COMMON_TOOLS)+([NAV] if lane=="TREATMENT" and self.nav else []),
                   "tool_choice":"auto"})
        require(len(request)<=MAX_FRAME)
        try: ident=self.ledger.admit(lane,stage,sha(request))
        except RuntimeError as exc:
            if type(exc).__name__=="Hold" and type(exc).__module__==type(self.ledger).__module__:
                raise Stop("LEDGER_UNKNOWN" if self.ledger.stopped else "LEDGER_ADMISSION_STOP") from None
            raise
        self.n=ident
        try:
            self.audit.put(f"{ident:03d}-request.json",request)
            # Reservation exists; deadline must be checked again after durable audit
            # and immediately before transmission. On expiry retain UNKNOWN reserve.
            now=self.ledger.clock()
            require(type(now) is int and self.ledger.start_ns<=now<self.ledger.start_ns+90*60*1_000_000_000)
            raw=self.transport(request)
            require(type(raw) is bytes and 0<len(raw)<=MAX_FRAME)
            self.audit.put(f"{ident:03d}-response.json",raw)
            e,msg,calls,cutoff=envelope(raw)
            require(type(e.get("usage")) is dict)
            if cutoff: require(type(e["usage"].get("completion_tokens")) is int and 0<e["usage"]["completion_tokens"]<=MAX_COMPLETION)
        except BaseException:
            self.ledger.unknown(ident)
            raise Stop("UNKNOWN_PROVIDER") from None
        try:
            self.ledger.complete(ident,{"model":e["model"],"fingerprint":e["system_fingerprint"],"response_sha":sha(raw),"usage":{k:e["usage"].get(k) for k in ("prompt_tokens","prompt_cache_hit_tokens","prompt_cache_miss_tokens","completion_tokens","total_tokens")}},disposition="METERED_TRUNCATED" if cutoff else "USABLE")
        except RuntimeError as exc:
            if type(exc).__name__=="Hold" and type(exc).__module__==type(self.ledger).__module__:
                raise Stop("LEDGER_COMPLETION_UNKNOWN") from None
            raise
        if cutoff:
            self.audit.put(f"{ident:03d}-truncated.json",c({"status":CUTOFF_STATE,"response_sha256":sha(raw),"request_sha256":sha(request),"finish_reason":"length","completion_tokens":e["usage"]["completion_tokens"],"partial_execution":False,"replayed":False}))
        return msg,calls,cutoff

    def _tools(self,lane,a,calls):
        """Translate explicit flat writes only; old adapter remains final authority."""
        try:
            decoded=[]
            for x in calls:
                name=x["function"]["name"];args=parse(x["function"]["arguments"].encode("utf-8"),2*65536+4096)
                if type(args) is not dict:return rejected(calls,"INVALID_ARGUMENT_SHAPE")
                if name=="workspace_batch":
                    if set(args)!={"calls"} or type(args["calls"]) is not list or not args["calls"]:
                        return rejected(calls,"INVALID_ARGUMENT_SHAPE")
                    if any(type(op) is not dict or type(op.get("op")) is not str for op in args["calls"]):
                        return rejected(calls,"INVALID_READ_BATCH")
                    if any(op["op"] in ("replace","replace_lines","run_tests") for op in args["calls"]):
                        return rejected(calls,"USE_FLAT_MUTATION_OR_TEST")
                    if any(op["op"] not in READ_OPS for op in args["calls"]):
                        return rejected(calls,"INVALID_READ_BATCH")
                elif name in FLAT:
                    if len(calls)!=1:return rejected(calls,"SINGLETON_REQUIRED")
                    op,keys=FLAT[name]
                    if set(args)!=keys:return rejected(calls,"INVALID_ARGUMENT_SHAPE")
                    translated=dict(op=op,**args)
                    if name=="create_file":translated["old_sha256"]=None
                    args={"calls":[translated]}
                elif name=="source_navigate":
                    valid(lane=="TREATMENT" and self.nav is not None and set(args)=={"source_name","test_name","target","excerpt_ids"} and len(calls)==1)
                    valid(all(type(args[k]) is str for k in ("source_name","test_name","target")) and type(args["excerpt_ids"]) is list)
                else:return rejected(calls,"INVALID_TOOL_REQUEST")
                decoded.append((name,args))
        except (Invalid,UnicodeError,TypeError,KeyError):
            return rejected(calls,"INVALID_ARGUMENT_SHAPE")
        # Any corruption relative to trusted lane is terminal, not model error.
        snap=a._snapshot()
        if decoded[0][0]=="source_navigate":
            args=decoded[0][1]
            names=(args["source_name"],args["test_name"])
            try:
                valid(names[0]!=names[1] and all(n in snap and n.endswith(".py") for n in names))
                selected=tuple((n,snap[n],sha(snap[n])) for n in names)
                raw=self.nav(selected,*names,args["target"],args["excerpt_ids"])
                r=parse(raw,128*1024)
                valid(type(r) is dict)
                # Same stage output accounting: nav cannot reset or bypass envelope budget.
                valid(len(c([r]))<=min(a._remaining,128*1024))
            except (ValueError,TypeError,Invalid): return [{"status":"INVALID_NO_EFFECT"}]
            a._remaining-=len(c([r]))
            return [r]
        batches=[args["calls"] for _,args in decoded]
        all_calls=[op for batch in batches for op in batch]
        name=decoded[0][0]
        if name in ("create_file","replace_file","replace_lines"):
            op=all_calls[0];n=op["name"]
            if type(n) is not str or n not in EDIT or n not in a._manifest or a._manifest[n]=="read_only":
                return rejected(calls,"EDIT_SLOT_NOT_PERMITTED")
            if name=="create_file":
                if n in snap or a._manifest[n]!="new":return rejected(calls,"CREATE_SLOT_NOT_ABSENT")
            else:
                if n not in snap:return rejected(calls,"CREATE_FILE_REQUIRED")
                if a._manifest[n]!="replace":return rejected(calls,"EDIT_SLOT_NOT_PERMITTED")
                if type(op["old_sha256"]) is not str or op["old_sha256"]!=sha(snap[n]):
                    return rejected(calls,"STALE_OR_INVALID_SHA256")
                if name=="replace_lines":
                    old=snap[n];start,end=op["start"],op["end"]
                    # Use only LF physical lines and exact old terminator semantics for the diagnostic.
                    count=old.count(b"\n")+(1 if old and not old.endswith(b"\n") else 0)
                    sep="\r\n" if b"\r\n" in old else "\n"
                    if type(start) is int and type(end) is int and 1<=start<=end<count and type(op["text"]) is str and op["text"] and not op["text"].endswith(sep):
                        return rejected(calls,"REPLACEMENT_REQUIRES_FINAL_NEWLINE")
        if name=="read_page" and type(all_calls[0].get("name")) is str and all_calls[0]["name"] in a._manifest and all_calls[0]["name"] not in snap:
            return rejected(calls,"READ_SLOT_ABSENT")
        # Legacy exact line range remains refused. This only changes explanation.
        for op in all_calls:
            if op.get("op")=="lines" and type(op.get("name")) is str and op["name"] in snap:
                b=snap[op["name"]];count=b.count(b"\n")+(1 if b and not b.endswith(b"\n") else 0)
                start,end=op.get("start"),op.get("end")
                if type(start) is int and type(end) is int and 1<=start<=end and (end>count or end-start>=200):
                    return rejected(calls,"LEGACY_LINE_RANGE")
        try:
            a._validate(all_calls,snap)
            if len(calls)>1:
                valid(all(op["op"] in READ_OPS for op in all_calls))
        except (ValueError,TypeError,KeyError,RecursionError):
            return rejected(calls,"INVALID_READ_BATCH" if name in ("workspace_batch","read_page") else "INVALID_EDIT_OR_TEST")
        try: result=parse(a.batch(c(all_calls)),128*1024)
        except self.adapter.Hold:
            require(not a._poisoned and a._snapshot()==snap)
            return rejected(calls,"INVALID_EDIT_OR_TEST")
        require(type(result) is list and len(result)==len(all_calls))
        if all_calls[0]["op"]=="run_tests":
            runner_result(c(result[0])) # infrastructure/cleanup failure terminal
        out=[];offset=0
        for batch in batches:
            out.append(result[offset:offset+len(batch)]);offset+=len(batch)
        return out

    def stage(self,lane,stage):
        manifest,expected=self.states[lane]
        # Only a known previous checkpoint creates a fresh stage budget.
        def verified_runner(suite,snapshot):
            raw,r=self._test(suite,dict(snapshot));return raw
        a=self.adapter.Adapter(self.root/lane,manifest,verified_runner)
        try:
            require(a._snapshot()==expected)
            prior=self.prior[lane]
            user={"contract":self.contract,"stage":stage,"goal":GOALS[stage],"own_previous_handoff":prior}
            messages=[{"role":"system","content":SYSTEM},{"role":"user","content":c(user).decode()}]
            seen_ids=set();final=None;count=0;cutoffs=0
            for _ in range(STAGE_MAX):
                msg,calls,cutoff=self.call(lane,stage,messages);count+=1
                if cutoff:
                    cutoffs+=1
                    if cutoffs>=MAX_CUTOFFS: break
                    if count<STAGE_MAX:
                        # NO truncated assistant message / arguments / tool ID enters context.
                        messages.append({"role":"user","content":c({"host_status":CUTOFF_STATE,"stage":stage,"cutoff_number":cutoffs,"previous_request_was_metered":True,"instruction":"No part of that cutoff response was executed or retained in conversation. Continue with a distinct smaller action; inspect current hashes, create a small module or splice at most roughly 2000 model tokens. Never resend the previous request or incomplete tool arguments."}).decode()})
                    continue
                if not calls:
                    final=msg["content"];break
                require(not seen_ids.intersection(x["id"] for x in calls))
                seen_ids.update(x["id"] for x in calls)
                result=self._tools(lane,a,calls)
                require(len(result)==len(calls))
                messages.append(msg)
                for x,r in zip(calls,result):
                    b=c(r);self.audit.put(f"{self.n:03d}-tool-{len(messages):03d}.json",b)
                    messages.append({"role":"tool","tool_call_id":x["id"],"content":b.decode()})
            snap=a._snapshot()
            # Actual host-controlled public suites, independent of model assertion.
            tests={};test_feedback={}
            for suite in STAGE_SUITES[stage]:
                require(self.ledger.clock()<self.ledger.start_ns+90*60*1_000_000_000)
                raw,r=self._test(suite,snap)
                self.audit.put(f"{lane}-{stage}-{suite}.json",raw)
                tests[suite]=r["status"]
                test_feedback[suite]={k:r[k] for k in ("status","exit_code","stdout","stderr","truncated")}
            passed=final is not None and all(x=="PASS" for x in tests.values())
            # No false transition of immutable slots; NEW->REPLACE only exact new readback.
            next_manifest=dict(manifest)
            for n,m in manifest.items():
                if m=="read_only":require(snap[n]==expected[n])
                if m=="new" and n in snap:next_manifest[n]="replace"
            require({n for n,m in next_manifest.items() if m!="new"}==set(snap))
            report={"lane":lane,"stage":stage,"calls":count,"model_finished":final is not None,
                    "tests":tests,"metered_cutoffs":cutoffs,"cutoff_limit_reached":cutoffs>=MAX_CUTOFFS,"status":"PUBLIC_STAGE_PASS" if passed else "PUBLIC_STAGE_INCOMPLETE",
                    "source_hashes":{n:sha(b) for n,b in snap.items()}}
            for n,b in snap.items(): self.audit.put(f"{lane}-{stage}-source-{n}",b)
            self.audit.put(f"{lane}-{stage}-checkpoint.json",c({"report":report,"manifest":next_manifest}))
            self.reports.append(report)
            self.states[lane]=(next_manifest,snap)
            self.prior[lane]={"stage":stage,"handoff":final,"public_tests":test_feedback,"metered_cutoffs":cutoffs,"status":report["status"]}
        finally: a.close()

    def run(self):
        require(not self.stopped and not self.reports and self.n==0)
        try:
            for stage in range(1,5):
                for lane in (LANES if stage%2 else LANES[::-1]):
                    self.stage(lane,stage)
            status="FINISHED_PUBLIC_STAGES_UNSCORED"
        except BaseException as exc:
            self.stopped=True;status="TERMINAL_NO_RESUME"
            self.terminal_reason=str(exc) if type(exc) is Stop and re.fullmatch(r"[A-Z_]{1,64}",str(exc)) else type(exc).__name__
        summary={"status":status,"reports":self.reports,"attempted_calls":self.n,"formal_quality":False,"resume_authorized":False,"terminal_reason":self.terminal_reason}
        self.audit.put("summary.json",c(summary))
        return summary
