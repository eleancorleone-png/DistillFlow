"""111 hosted witness: explicit retain and no-recompute exact local result reopen."""
import argparse
import ctypes
import errno
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import zipfile


MANIFEST = "bundle-manifest.json"
INERT = "SOURCE-PROVENANCE.json"
BOUND = 32 * 1024 * 1024
PHASE = "BOOT"
FAULT = "UNCLASSIFIED"


class Hold(Exception):
    pass


def need(ok, label):
    if not ok:
        raise Hold(label)


def sha(raw):
    return sha256(raw).hexdigest()


def unique(pairs):
    obj = dict(pairs)
    need(len(obj) == len(pairs), "DUPLICATE_WIRE_FIELD")
    return obj


def row(raw):
    need(type(raw) is bytes and 0 < len(raw) <= 524288, "WIRE_BOUND")
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    need(type(obj) is dict, "WIRE_SHAPE")
    return obj


def reparse(info):
    return bool(getattr(info, "st_file_attributes", 0) & 0x400)


def plain(path, *, directory=False):
    st = path.lstat()
    need(not reparse(st) and (stat.S_ISDIR(st.st_mode) if directory else
         stat.S_ISREG(st.st_mode) and st.st_nlink == 1), "FIXTURE_OBJECT")
    return st


def capture(workspace):
    """Independent observational equality; ignore access-time effects of reads."""
    entries, todo = {}, [workspace]
    while todo:
        path = todo.pop()
        rel = path.relative_to(workspace).as_posix()
        st = path.lstat()
        need(len(entries) < 15000, "SNAPSHOT_MEMBERS")
        kind = stat.S_IFMT(st.st_mode)
        payload = None
        if reparse(st) or stat.S_ISLNK(st.st_mode):
            payload = "INDIRECT_NOT_FOLLOWED"
        elif stat.S_ISDIR(st.st_mode):
            todo.extend(path.iterdir())
        else:
            need(stat.S_ISREG(st.st_mode) and st.st_size <= BOUND, "SNAPSHOT_FILE")
            payload = sha(path.read_bytes())
        entries[rel] = (kind, st.st_mode, st.st_dev, st.st_ino, st.st_nlink,
                        st.st_size, st.st_mtime_ns, payload)
    return entries


def launch(tool, *argv, cwd):
    global FAULT
    result = subprocess.run([sys.executable, "-I", "-B", "-S", str(tool), *map(str,argv)],
                            cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    need(len(result.stdout) <= 524288 and len(result.stderr) <= 4096, "PROCESS_BOUND")
    FAULT = "EXIT_" + str(result.returncode) if 0 <= result.returncode <= 999 else "EXIT_OTHER"
    return result


def checkout_unavailable(probe):
    try:
        fd = os.open(probe, os.O_RDONLY | getattr(os, "O_BINARY", 0))
    except FileNotFoundError:
        return sys.platform.startswith("linux")
    except PermissionError:
        return os.name == "nt"
    else:
        os.close(fd)
        return False


def create_workspace(root, label, a):
    work = root / label
    work.mkdir(mode=0o700)
    ready = launch(a.installer, "init-workspace", work, cwd=root)
    need(ready.returncode == 0 and not ready.stderr and row(ready.stdout) ==
         {"status":"WORKSPACE_READY"}, "WORKSPACE_INIT")
    installed = launch(a.installer, "install", a.bundle, "--sha256", a.sha256,
                       "--workspace", work, cwd=root)
    need(installed.returncode == 0 and not installed.stderr, "INSTALL_EXTERNAL")
    receipt = row(installed.stdout)
    need(receipt.get("status") == "FILES_INSTALLED_NOT_EXECUTED" and receipt.get("sha256") == a.sha256
         and receipt.get("workspace_relative_path") == a.package_label, "INSTALL_RECEIPT")
    target = work / a.package_label
    plain(target,directory=True)
    return work, target


def verify(a, work, *, pin=None, success=None, expected_reasons=()):
    global FAULT
    before = capture(work)
    r = launch(a.installer,"verify-installed",a.bundle,"--sha256",pin or a.sha256,
               "--workspace",work,cwd=a.scratch)
    need(capture(work) == before, "VERIFIER_CHANGED_WORKSPACE")
    current_reason = None
    if r.returncode == 2 and r.stdout == b"" and r.stderr:
        try:
            refused = row(r.stderr)
            code = refused.get("reason")
            if set(refused) == {"status","reason"} and refused.get("status") == "HOLD" and \
               type(code) is str and re.fullmatch(r"VERIFY_INSTALLED_[A-Z0-9_]{1,40}",code):
                current_reason = code
        except (ValueError, Hold):
            pass
    if current_reason is not None:
        FAULT = current_reason  # diagnostic only; never consulted by an assertion
    if success is not None:
        need(r.returncode == 0 and r.stderr == b"" and row(r.stdout) == success, "MATCH_EXPECTED")
    else:
        need(r.returncode == 2 and r.stdout == b"" and current_reason is not None
             and current_reason in expected_reasons, "HOLD_EXPECTED")


PROJECT_FILE=".df-personal-offline-project.json"
DRAFT_FILE=".df-personal-offline-draft.json"
HOLD=b"PERSONAL_DRAFT_WORKSPACE_HOLD"
SCOPE="LOCAL_CONSISTENCY_ONLY"
TASKS=(
    b"Goal: Check public calendar envelopes in shelf 106.\r\nRequirement: Retain folder 11.\r\nInference: Keep indigo cover as an optional clue.\r\n",
    b"Goal: Count public pamphlets in dock 106.\r\nRequirement: Retain basket 24.\r\nInference: Use lavender cover only as a clue.\r\n",
)
SAFETY=("dispatch","release","execution_eligible","formal_acceptance")


def canonical(doc):
    return json.dumps(doc,allow_nan=False,ensure_ascii=False,sort_keys=True,
                      separators=(",",":")).encode("utf-8")


def windows_tool(name,*args,cwd):
    global FAULT
    tool=Path(os.environ["SystemRoot"])/"System32"/name
    p=subprocess.run([str(tool),*map(str,args)],cwd=cwd,stdin=subprocess.DEVNULL,
                     capture_output=True,timeout=15)
    if p.returncode!=0:
        FAULT="WINDOWS_TOOL_"+str(p.returncode) if 0 <= p.returncode <= 999 else "WINDOWS_TOOL_OTHER"
    need(p.returncode == 0 and len(p.stdout) <= 65536 and len(p.stderr) <= 4096,"FIXTURE_NATIVE_TOOL")
    return p.stdout


def private(path,sid,*,unsafe=False):
    path.mkdir()
    # Same empty fixture ACL construction as the established 047 run, no product repair.
    windows_tool("icacls.exe",path,"/grant:r","*"+sid+":(OI)(CI)F","*S-1-5-18:(OI)(CI)F",
                 "*S-1-5-32-544:(OI)(CI)F",cwd=path.parent)
    windows_tool("icacls.exe",path,"/inheritance:r",cwd=path.parent)
    if unsafe:
        windows_tool("icacls.exe",path,"/grant:r","*S-1-5-11:(RX)",cwd=path.parent)
    need(not list(path.iterdir()),"PRIVATE_SETUP_EMPTY")


def current_windows_sid(cwd):
    import csv
    data=windows_tool("whoami.exe","/user","/fo","CSV","/nh",cwd=cwd)
    rows=list(csv.reader(data.decode("oem").strip().splitlines()))
    need(len(rows) == 1 and len(rows[0]) == 2 and
         re.fullmatch(r"S-1-5-21(?:-[0-9]+){4}",rows[0][1]),"ORDINARY_SID")
    return rows[0][1]


def refusal(p):
    return p.returncode==2 and p.stdout==b"" and p.stderr in (HOLD+b"\n",HOLD+b"\r\n")


DENIAL_AUDIT = """
import os,runpy,sys
class UnexpectedAction(BaseException): pass
launcher,protected,*parts=sys.argv[1:]
selected=os.path.normcase(os.path.abspath(protected))
def guard(event,args):
    if event in ('socket.bind','socket.connect','subprocess.Popen','os.system','os.exec','os.posix_spawn'):
        raise UnexpectedAction('unsupported transport or worker')
    if event=='open' and isinstance(args[0],(str,bytes)):
        path=os.path.normcase(os.path.abspath(os.fsdecode(args[0])))
        if path==selected:
            raise UnexpectedAction('premature selected content read')
sys.addaudithook(guard)
sys.argv=[launcher,*parts]
runpy.run_path(launcher,run_name='__main__')
"""


def no_selected_read(launcher,cwd,selected,*args):
    p=subprocess.run([sys.executable,"-I","-B","-S","-c",DENIAL_AUDIT,str(launcher),
                      str(selected),"personal-draft",*map(str,args)],cwd=cwd,
                     stdin=subprocess.DEVNULL,capture_output=True,timeout=30)
    need(refusal(p),"NO_SELECTED_READ_OR_TRANSPORT_ON_REFUSAL")


def run_draft(launcher,cwd,*args):
    return launch(launcher,"personal-draft",*args,cwd=cwd)


def accepted(p):
    need(p.returncode == 0 and not p.stderr,"DRAFT_PRODUCT_SUCCESS")
    return row(p.stdout)


def assert_hold(launcher,cwd,observe,*args):
    before=[capture(p) for p in observe]
    p=run_draft(launcher,cwd,*args)
    need([capture(q) for q in observe] == before,"REFUSAL_MUTATED_FILES")
    need(refusal(p),"STRICT_HOLD")


def open_opts(root,identity):
    # Intentionally no manually conveyed digest or capsule.
    return ["open","--directory",str(root),"--project-id",identity]


def save_opts(root,identity,source,pin,*,approve=True):
    args=["save","--directory",str(root),"--project-id",identity,
          "--draft-capsule",str(source),"--draft-capsule-sha256",pin]
    return args+["--confirm-save"] if approve else args


def created(launcher,cwd,root):
    from uuid import UUID
    result=accepted(run_draft(launcher,cwd,"create","--directory",root,"--confirm-create"))
    identity=result.get("project_id")
    need(type(identity) is str and str(UUID(identity)) == identity and UUID(identity).version == 4
         and result == {"status":"LOCAL_DRAFT_PROJECT_CREATED","project_id":identity,"scope":SCOPE}
         and {p.name for p in root.iterdir()} == {PROJECT_FILE},"EXACT_PROJECT_CREATION")
    return identity


def byte_oracle(launcher,cwd,source,original):
    import base64
    args=["--file",str(source),"--sha256",sha(original)]
    direct=launch(launcher,"task-intent-prepare",*args,cwd=cwd)
    retained=launch(launcher,"task-intent-prepare",*args,"--retain-draft",cwd=cwd)
    native=accepted(direct)
    expected=accepted(retained)
    need(expected == {"schema":"DF-LOCAL-DRAFT/1","source_b64":base64.b64encode(original).decode("ascii"),
                      "source_sha256":sha(original),"prepared_sha256":sha(canonical(native))}
         and retained.stdout == canonical(expected)+os.linesep.encode("ascii"),"NATIVE_058_WIRE")
    req=native["instruction_request"]
    raw=base64.b64decode(req["original_b64"],validate=True)
    native_rows=row(raw)["records"]
    need(native["status"] == "UNSENT" and native["origin"] == "UNVERIFIED"
         and all(native.get(key) is False for key in SAFETY)
         and "reference_only" not in native and native["selected_sha256"] == sha(original)
         and req["sha256"] == sha(raw) and req["source_sha256"] == sha(original)
         and [r["role"] for r in native_rows] == ["goal","confirmed","inferred"],"NATIVE_ROLES_AND_PINS")
    return retained.stdout,native


def reader_oracle(launcher,cwd,wire,expected,path):
    # User selects this independent oracle input only for comparison, never for workspace reopen.
    path.write_bytes(wire)
    p=launch(launcher,"task-intent-prepare","--draft-capsule",path,
             "--draft-capsule-sha256",sha(wire),cwd=cwd)
    need(accepted(p)==expected,"091_MACHINE_ORACLE")


ENTRY="guided-first-offline-draft"
GUIDED_HOLD=b"GUIDED_FIRST_OFFLINE_DRAFT_HOLD"
GUIDED_UNKNOWN=b"GUIDED_FIRST_OFFLINE_DRAFT_WRITE_UNKNOWN"


def put(path,data):
    with path.open("xb") as f:
        need(f.write(data)==len(data),"FIXTURE_WRITE")
    return path


def options(root,source,pin):
    return (ENTRY,"--directory",str(root),"--task-source",str(source),"--task-source-sha256",pin)


def hold_result(proc):
    global FAULT
    if proc.stderr.rstrip(b"\r\n")==GUIDED_UNKNOWN:
        FAULT="PRODUCT_WRITE_UNKNOWN_STOP_NO_REPLAY"
        raise Hold("GUIDED_WRITE_RESULT_UNKNOWN")
    need(proc.returncode==2 and proc.stderr in (GUIDED_HOLD+b"\n",GUIDED_HOLD+b"\r\n"),
         "GUIDED_STRICT_HOLD")


def rejects(launch_path,cwd,observed,*opts):
    prior=[capture(p) for p in observed]
    p=launch(launch_path,*opts,cwd=cwd)
    hold_result(p)
    need(p.stdout==b"" and [capture(q) for q in observed]==prior,"NO_PROMPT_NO_WRITE_HOLD")


class Guided:
    def __init__(self,launcher,cwd,args):
        self.p=subprocess.Popen([sys.executable,"-I","-B","-S",str(launcher),*args],cwd=cwd,
                                stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        self.finished=False

    def __enter__(self):
        return self

    def __exit__(self,*exc):
        if self.p.poll() is None:
            self.p.kill()
            self.p.wait(timeout=10)
        for stream in (self.p.stdin,self.p.stdout,self.p.stderr):
            if stream is not None: stream.close()

    def read(self):
        import queue
        import threading
        q=queue.Queue()
        def pump():
            q.put(self.p.stdout.readline(524289))
        t=threading.Thread(target=pump,daemon=True)
        t.start()
        try:
            wire=q.get(timeout=25)
        except queue.Empty:
            raise Hold("GUIDED_PROMPT_OR_PREVIEW_TIMEOUT") from None
        t.join(2)
        need(not t.is_alive(),"GUIDED_READER_JOIN")
        if not wire:
            proc=self.finish()
            if proc.stderr.rstrip(b"\r\n")==GUIDED_UNKNOWN: hold_result(proc)
            if proc.stderr.rstrip(b"\r\n")==KEEP_UNKNOWN: keep_hold(proc)
            raise Hold("GUIDED_PREMATURE_EXIT")
        doc=row(wire)
        need(wire==canonical(doc)+b"\n","EXACT_GUIDED_CANONICAL_LF")
        return doc

    def send(self,line):
        data=(line+"\n").encode("ascii")
        need(0<len(data)<=128 and self.p.stdin.write(data)==len(data),"GUIDED_VALID_CONFIRMATION_INPUT")
        self.p.stdin.flush()

    def finish(self):
        global FAULT
        need(not self.finished,"GUIDED_NOT_REPLAYED")
        self.finished=True
        out,err=self.p.communicate(timeout=30)
        code=self.p.returncode
        FAULT="EXIT_"+str(code) if 0<=code<=999 else "EXIT_OTHER"
        return subprocess.CompletedProcess([],code,out,err)


def prompt(doc,status,identity=None):
    from uuid import UUID
    pid=doc.get("project_id")
    nonce=doc.get("challenge")
    need(type(pid) is str and str(UUID(pid))==pid and UUID(pid).version==4
         and (identity is None or pid==identity)
         and type(nonce) is str and re.fullmatch(r"[0-9a-f]{64}",nonce)
         and doc=={"status":status,"project_id":pid,"challenge":nonce},"EXACT_GUIDED_PROMPT")
    return pid,nonce


def create_then_preview(flow,root,expected,*,verify_before=None):
    pid,create=prompt(flow.read(),"CONFIRM_CREATE")
    need(not list(root.iterdir()),"BEFORE_CREATE_NO_FILES")
    if verify_before is not None: verify_before()
    flow.send("CONFIRM CREATE "+create)
    received=flow.read()
    need(received=={"status":"UNSENT_PREVIEW","w06":expected},"EXACT_NATIVE_W06_PREVIEW")
    _,save=prompt(flow.read(),"CONFIRM_SAVE",pid)
    need(create!=save and {p.name for p in root.iterdir()}=={PROJECT_FILE},
         "CREATE_THEN_DISTINCT_SAVE_WITH_ONLY_MARKER")
    return pid,create,save


def check_stopped(flow,identity=None):
    stopped=flow.finish()
    hold_result(stopped)
    if identity is None:
        need(stopped.stdout==b"","NO_CREATE_NO_RESULT")
    else:
        doc={"status":"CREATED_NOT_SAVED","project_id":identity}
        need(row(stopped.stdout)==doc and stopped.stdout==canonical(doc)+b"\n",
             "ACCURATE_CREATED_NOT_SAVED")


V2="local-draft-revision-v2"
REVIEW="local-draft-revision-review"
V2_HOLD=b"LOCAL_DRAFT_REVISION_HOLD"
V2_UNKNOWN=b"LOCAL_DRAFT_REVISION_WRITE_UNKNOWN"
REVISION_FILE=".df-personal-offline-revision-1.json"
PENDING=".df-personal-offline-pending-"
EDIT=b"Goal: Refile public envelopes in shelf 108.\nRequirement: Retain folder 15 from /public/labels.\nInference: Treat amber underlay as a clue.\n"
AMBIGUOUS=b"Goal: Check public shelves.\nConflict: Which public shelf applies?\n"


def put(path,data):
    with path.open("xb") as f:
        need(f.write(data)==len(data),"FIXTURE_WRITE")
    return path


def revise_args(command,root,identity,source,source_pin,review_pin=None):
    opt=[command,"--directory",str(root),"--project-id",identity,"--revised-source",str(source),
         "--revised-source-sha256",source_pin]
    return ([V2,"retain",*opt[1:],"--review-sha256",review_pin] if command==V2 else opt)


def open_v2(root,identity,original=False):
    args=[V2,"open","--directory",str(root),"--project-id",identity]
    return args+["--original"] if original else args


def v2_refusal(p):
    global FAULT
    error=p.stderr.rstrip(b"\r\n")
    if error==V2_UNKNOWN:
        FAULT="PRODUCT_WRITE_UNKNOWN_STOP_NO_REPLAY"
        raise Hold("WRITE_EFFECT_UNKNOWN")
    return p.returncode==2 and p.stdout==b"" and p.stderr in (V2_HOLD+b"\n",V2_HOLD+b"\r\n")


def hold(launcher,cwd,observed,*args):
    before=[capture(x) for x in observed]
    p=launch(launcher,*args,cwd=cwd)
    need(v2_refusal(p),"PRODUCT_STRICT_HOLD")
    need([capture(x) for x in observed]==before,"REFUSAL_SCOPE_CHANGED")


def accepted_review(launcher,cwd,root,ident,path,pin):
    p=launch(launcher,*revise_args(REVIEW,root,ident,path,pin),cwd=cwd)
    r=accepted(p)
    need(r.get("status")=="LOCAL_DRAFT_INTENT_REVIEW" and r.get("scope")==SCOPE
         and r.get("origin")=="UNVERIFIED" and all(r.get(k) is False for k in SAFETY)
         and r["inputs"]["revised_source_sha256"]==pin,"NATIVE_107_LOCAL_ONLY")
    return p.stdout,r


def check_open(launcher,cwd,root,identity,wire,native,*,current,chosen,explicit_original=False):
    import base64
    p=launch(launcher,*open_v2(root,identity,explicit_original),cwd=cwd)
    doc=accepted(p)
    need(doc=={"status":"LOCAL_DRAFT_V2_OPENED","project_id":identity,"scope":SCOPE,
               "current":current,"selected":chosen,"draft_sha256":sha(wire),"draft_size":len(wire),
               "draft_capsule_b64":base64.b64encode(wire).decode("ascii"),"draft":native},
         "EXACT_NATIVE_V2_OPEN")


def retain_with_decision(launcher,cwd,args,identity,source_pin,review_pin,decide,*,accepted_save=False):
    import queue
    import threading
    global FAULT
    p=subprocess.Popen([sys.executable,"-I","-B","-S",str(launcher),*args],cwd=cwd,
                       stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    q=queue.Queue()
    def receive():
        q.put(p.stdout.readline(4097))
    t=threading.Thread(target=receive,daemon=True)
    try:
        t.start()
        try: ready=q.get(timeout=20)
        except queue.Empty: raise Hold("CONFIRM_PROMPT_TIMEOUT") from None
        t.join(2)
        need(not t.is_alive(),"CONFIRM_READER_STOPPED")
        if not ready:
            out,err=p.communicate(timeout=8)
            v2_refusal(subprocess.CompletedProcess(args,p.returncode,out,err))
            FAULT="NO_CONFIRM_PROMPT_EXIT_"+str(p.returncode) if type(p.returncode) is int and 0<=p.returncode<=999 else "NO_CONFIRM_PROMPT"
            raise Hold("NO_CONFIRM_PROMPT")
        prompt=row(ready)
        nonce=prompt.get("challenge")
        need(type(nonce) is str and re.fullmatch(r"CONFIRM REVISION [0-9a-f]{64}",nonce)
             and prompt=={"status":"CONFIRM_LOCAL_DRAFT_REVISION","project_id":identity,"scope":SCOPE,
                          "revised_source_sha256":source_pin,"review_sha256":review_pin,
                          "challenge":nonce,"timeout_seconds":60},"EXACT_BOUND_SHOWN_PROMPT")
        decision=decide(nonce)
        payload=b"" if decision is None else (decision+"\n").encode("ascii")
        out,err=p.communicate(input=payload,timeout=30)
        if not accepted_save:
            need(v2_refusal(subprocess.CompletedProcess(args,p.returncode,out,err)),
                 "CONFIRM_DECLINED_OR_REPLAYED")
            return nonce,None
        if p.returncode!=0 or err:
            v2_refusal(subprocess.CompletedProcess(args,p.returncode,out,err))
            FAULT="CONFIRMED_SAVE_HOLD" if err.rstrip(b"\r\n")==V2_HOLD else "CONFIRMED_SAVE_OTHER"
            raise Hold("CONFIRMED_SAVE_NOT_SUCCESS")
        return nonce,row(out)
    finally:
        if p.poll() is None:
            p.kill()
            p.wait(timeout=10)
        for stream in (p.stdin,p.stdout,p.stderr):
            if stream is not None: stream.close()


VERIFY_CURRENT="current-offline-draft-verify"
VERIFY_HOLD=b"CURRENT_OFFLINE_DRAFT_VERIFY_HOLD"
ROLES=("baseline","proposal","policy")
MATERIAL_SOURCE=b"def tally(n):\r\n    return n + 7\r\n"
GUIDE_TASK=b"Goal: Count synthetic lighthouse cards.\r\nRequirement: Keep the west stack.\r\nInference: Green label is a clue.\r\n"


def exact_proc(p,code):
    need(p.returncode==code and not p.stderr,"EXACT_EXIT_EXPECTED")
    return row(p.stdout)


def denied_current(p):
    need(p.returncode==2 and p.stdout==b"" and
         p.stderr in (VERIFY_HOLD+b"\n",VERIFY_HOLD+b"\r\n"),"CURRENT_VERIFY_EXACT_HOLD")


def role_args(material,pins,include_paths=False):
    return [x for role in ROLES for x in (
        ["--"+role,str(material[role]),"--"+role+"-sha256",pins[role]]
        if include_paths else ["--"+role+"-sha256",pins[role]])]


def new_args(mode,root,identity):
    return [VERIFY_CURRENT,mode,"--directory",str(root),"--project-id",identity]


def staged_guided(launcher,cwd,root,source,expected):
    with Guided(launcher,cwd,options(root,source,sha(source.read_bytes()))) as flow:
        identity,_,nonce=create_then_preview(flow,root,expected)
        flow.send("CONFIRM SAVE "+nonce)
        out=flow.finish()
        if out.stderr.rstrip(b"\r\n")==GUIDED_UNKNOWN: hold_result(out)
        need(exact_proc(out,0)=={"status":"SAVED","project_id":identity},"109_GUIDED_SEED")
    return identity


def case_rows(expected_second):
    def cell(actual,expected):
        return dict(actual=actual,status="matched" if actual==expected else "mismatch")
    return [dict(number=1,expected=5,baseline=cell(10,5),candidate=cell(5,5)),
            dict(number=2,expected=expected_second,baseline=cell(3,expected_second),
                 candidate=cell(-2,expected_second))]


KEEP="local-verify-result"
KEEP_LEAF=".df-personal-offline-verify-result.json"
KEEP_HOLD=b"LOCAL_VERIFY_RESULT_HOLD"
KEEP_UNKNOWN=b"LOCAL_VERIFY_RESULT_WRITE_UNKNOWN"
OPEN_AUDIT = """
import json,os,runpy,sys
class ForbiddenObservation(BaseException): pass
launcher,blocked,*raw=sys.argv[1:]
norm=lambda x:os.path.normcase(os.path.abspath(os.fsdecode(x)))
blocked={norm(p) for p in json.loads(blocked)}
def observe(frame,event,unused):
    if event=='call' and (os.path.basename(frame.f_code.co_filename),frame.f_code.co_name) in {
        ('selected_integer_review.py','_bound_review'),('selected_integer_review.py','_comparison'),
        ('selected_integer_review.py','_evaluate_proposal'),
        ('pure_integer_data.py','_evaluate')}:
        raise ForbiddenObservation('open called integer evaluator')
def guard(event,args):
    if event in ('socket.bind','socket.connect','subprocess.Popen','os.system','os.exec','os.posix_spawn'):
        raise ForbiddenObservation('open attempted transport or child process')
    if event=='open' and isinstance(args[0],(str,bytes)) and norm(args[0]) in blocked:
        raise ForbiddenObservation('open attempted old material path')
sys.setprofile(observe)
sys.addaudithook(guard)
sys.argv=[launcher,*raw]
runpy.run_path(launcher,run_name='__main__')
"""


def keep_options(folder,identity,pin,material,pins):
    return [KEEP,"retain","--directory",str(folder),"--project-id",identity,
            "--expected-binding-sha256",pin,*role_args(material,pins,True)]


def open_keep(folder,identity,original=False):
    args=[KEEP,"open","--directory",str(folder),"--project-id",identity]
    return args+["--original"] if original else args


def keep_hold(p):
    global FAULT
    if p.stderr.rstrip(b"\r\n")==KEEP_UNKNOWN:
        FAULT="PRODUCT_WRITE_UNKNOWN_STOP_NO_REPLAY"
        raise Hold("UNKNOWN_KEEP_EFFECT")
    need(p.returncode==2 and p.stdout==b"" and p.stderr in
         (KEEP_HOLD+b"\r\n",KEEP_HOLD+b"\n"),"KEEP_EXACT_HOLD")


def keep_once(launcher,cwd,args,identity,binding,approve,at_prompt):
    with Guided(launcher,cwd,args) as flow:
        verdict=flow.read()
        expected={"status":"LOCAL_CANDIDATE_MATCHED","schema":"DF-LOCAL-OFFLINE-DRAFT-DATA-RESULT/1",
                  "scope":SCOPE,"origin":"UNVERIFIED","binding_sha256":binding,
                  "project_id":identity,"current":"REVISION",
                  "comparison":{"cases":case_rows(-2),"baseline_totals":{"matched":0,"mismatch":2},
                                "candidate_totals":{"matched":2,"mismatch":0}},
                  **dict.fromkeys(SAFETY,False)}
        need(verdict==expected,"ACTUAL_LOCAL_110_DATA_VERDICT")
        prompt_doc=flow.read()
        challenge=prompt_doc.get("challenge")
        need(type(challenge) is str and re.fullmatch(r"[0-9a-f]{64}",challenge)
             and prompt_doc=={"status":"CONFIRM_KEEP_LOCAL_VERIFY_RESULT","project_id":identity,
                              "challenge":challenge},"EXACT_KEEP_PROMPT_AFTER_VERDICT")
        at_prompt()
        if approve:
            flow.send("CONFIRM KEEP "+challenge)
        p=flow.finish()
        if p.stderr.rstrip(b"\r\n")==KEEP_UNKNOWN: keep_hold(p)
        if approve:
            need(p.returncode==0 and not p.stderr and p.stdout==
                 canonical({"status":"LOCAL_VERIFY_RESULT_KEPT","project_id":identity})+b"\n",
                 "EXACT_ELIGIBLE_KEEP_RECEIPT")
        else:
            keep_hold(p)
    return verdict,challenge


def read_only_open(launcher,cwd,args,vanilla,old_paths):
    probe=subprocess.run([sys.executable,"-I","-B","-S","-c",OPEN_AUDIT,str(launcher),
                          json.dumps([str(p) for p in old_paths]),*map(str,args)],cwd=cwd,
                         stdin=subprocess.DEVNULL,capture_output=True,timeout=30)
    need(probe.returncode==0 and not probe.stderr and probe.stdout==vanilla,
         "SCOPED_OPEN_WITHOUT_PYTHON_EVALUATOR_OR_EXTERNAL_ACCESS")


def windows_exercise(a,launcher,work):
    global PHASE
    import base64
    root=a.scratch/"keep-proof"
    root.mkdir()
    inputs,roles,cwd,moved=(root/n for n in ("inputs","roles","caller","moved"))
    for p in (inputs,roles,cwd,moved): p.mkdir()
    sid=current_windows_sid(root)
    personal,other,unsafe,second=(root/n for n in ("personal","other","unsafe","second"))
    for p in (personal,other,second): private(p,sid)
    private(unsafe,sid,unsafe=True)
    old=put(inputs/"old-task.txt",GUIDE_TASK)
    revision=put(inputs/"revised-task.txt",EDIT)
    old_wire,base_packet=byte_oracle(launcher,cwd,old,GUIDE_TASK)
    _,new_packet=byte_oracle(launcher,cwd,revision,EDIT)
    policy=canonical({"schema":"DF-INTEGER-REVIEW/1","target":"tally","signature":["n"],
                      "cases":[{"inputs":[3],"expected":5},{"inputs":[-4],"expected":-2}]})+b"\n"
    material=dict(zip(ROLES,(put(roles/"integer-data.txt",MATERIAL_SOURCE),
                             put(roles/"proposal.json",canonical({"before":"n + 7","after":"n + 2"})+b"\n"),
                             put(roles/"policy.json",policy))))
    pins={r:sha(p.read_bytes()) for r,p in material.items()}
    PHASE="REAL_109_AND_108_PROJECT_SETUP"
    display=row(base64.b64decode(base_packet["instruction_request"]["original_b64"],validate=True))
    identity=staged_guided(launcher,cwd,personal,old,display)
    peer=staged_guided(launcher,cwd,other,old,display)
    need(identity!=peer,"DISTINCT_PROJECTS")
    preview=[*new_args("--binding-preview",personal,identity),*role_args(material,pins)]
    prior=exact_proc(launch(launcher,*preview,cwd=cwd),0)["binding_sha256"]
    review,_=accepted_review(launcher,cwd,personal,identity,revision,sha(EDIT))
    _,saved=retain_with_decision(launcher,cwd,revise_args(V2,personal,identity,revision,sha(EDIT),sha(review)),
                                identity,sha(EDIT),sha(review),lambda token:token,accepted_save=True)
    need(saved["status"]=="LOCAL_DRAFT_REVISION_RETAINED","REAL_108_ACTIVE_REVISION")
    pv=exact_proc(launch(launcher,*preview,cwd=cwd),0)
    binding=pv["binding_sha256"]
    need(pv["current"]=="REVISION" and binding!=prior,"STALE_BINDING_CONTROL")
    second_id=staged_guided(launcher,cwd,second,old,display)
    second_prior=exact_proc(launch(launcher,*new_args("--binding-preview",second,second_id),
                                  *role_args(material,pins),cwd=cwd),0)["binding_sha256"]
    second_bytes=("Goal: Refile café envelopes in shelf 108.\n"
                  "Requirement: Retain folder 15.\n"
                  "Inference: OMIT_119_SYNTHETIC_DECOY.\n"
                  "Requirement: Keep the original order.\n").encode("utf-8")
    second_source=put(inputs/"second-revision.txt",second_bytes)
    second_review,_=accepted_review(launcher,cwd,second,second_id,second_source,sha(second_bytes))
    _,second_saved=retain_with_decision(launcher,cwd,revise_args(V2,second,second_id,second_source,sha(second_bytes),sha(second_review)),
                                       second_id,sha(second_bytes),sha(second_review),lambda token:token,accepted_save=True)
    need(second_saved["status"]=="LOCAL_DRAFT_REVISION_RETAINED","SECOND_ACTUAL_REVISION")
    second_preview=[*new_args("--binding-preview",second,second_id),*role_args(material,pins)]
    second_binding=exact_proc(launch(launcher,*second_preview,cwd=cwd),0)["binding_sha256"]
    need(second_binding!=binding and second_binding!=second_prior and second_id!=identity,
         "SECOND_PROJECT_DISTINCT_BINDING")
    second_keep=keep_options(second,second_id,second_binding,material,pins)
    second_result,_=keep_once(launcher,cwd,second_keep,second_id,second_binding,True,lambda:None)
    args=keep_options(personal,identity,binding,material,pins)
    PHASE="WRONG_CONTEXT_UNSAFE_AND_STALE_BEFORE_RESULT"
    baseline=[capture(x) for x in (root,work)]
    for rejected in (keep_options(personal,peer,binding,material,pins),
                     keep_options(other,peer,binding,material,pins),
                     keep_options(personal,identity,prior,material,pins),
                     keep_options(unsafe,identity,binding,material,pins)):
        keep_hold(launch(launcher,*rejected,cwd=cwd))
    need([capture(x) for x in (root,work)]==baseline,"NO_WRITES_ON_INELIGIBLE_CONTEXT")

    PHASE="CANCEL_AFTER_ACTUAL_VERDICT_THEN_ELIGIBLE_CONFIRM"
    def still_read_only():
        need([capture(x) for x in (root,work)]==baseline and not (personal/KEEP_LEAF).exists(),
             "NO_PRODUCT_WRITES_BEFORE_LIVE_KEEP")
    first,first_challenge=keep_once(launcher,cwd,args,identity,binding,False,still_read_only)
    still_read_only()
    kept,keep_challenge=keep_once(launcher,cwd,args,identity,binding,True,still_read_only)
    need(kept==first and keep_challenge!=first_challenge,"ACTUAL_DISPLAY_AND_EXACT_RETAIN")
    after=capture(root)
    p_rel=personal.relative_to(root).as_posix()
    new_leaf=(personal/KEEP_LEAF).relative_to(root).as_posix()
    need(set(after)==set(baseline[0])|{new_leaf} and all(
        baseline[0][path]==after[path] for path in baseline[0] if path!=p_rel),
        "EXACT_ONE_NEW_LEAF_CURRENT_ORIGINAL_UNTOUCHED")
    keep_hold(launch(launcher,*args,cwd=cwd))
    need(capture(root)==after,"DUPLICATE_NEVER_OVERWRITES")

    PHASE="LEGACY_AUTHORITY_REFUSES_ACTUAL_LOCAL_VERDICT"
    controls=root/"legacy-controls"
    controls.mkdir()
    raw=canonical(kept)+b"\n"
    verdict_file=put(controls/"local-only-verdict.json",raw)
    cap=put(controls/"independent-old-selected-capsule.json",old_wire)
    r=launch(launcher,"task-bound-verdict-readback","--file",verdict_file,"--expected-sha256",sha(raw),cwd=cwd)
    need(r.returncode==2 and r.stdout==b"" and
         r.stderr.rstrip(b"\r\n")==b"TASK_BOUND_VERDICT_READBACK_UNAVAILABLE","OLD_082_REFUSES_LOCAL")
    old_args=["task-intent-review","--draft-capsule",str(cap),"--draft-capsule-sha256",sha(old_wire),
              "--revised-source",str(revision),"--revised-source-sha256",sha(EDIT)]
    real=launch(launcher,*old_args,cwd=cwd)
    need(exact_proc(real,0)["status"]=="INTENT_CHANGE_REVIEW","ACTUAL_063_CONTROL_REPORT")
    need(exact_proc(launch(launcher,*old_args,"--use-reviewed-sha256",sha(real.stdout),cwd=cwd),0)["status"]=="UNSENT",
         "ACTUAL_063_CONTROL_PIN")
    rejected=exact_proc(launch(launcher,*old_args,"--use-reviewed-sha256",sha(raw),cwd=cwd),2)
    need(rejected=={"status":"HOLD","reason":"TASK_INTENT_REVIEW_UNAVAILABLE",**dict.fromkeys(SAFETY,False)},
         "OLD_063_REFUSES_LOCAL_RESULT")

    PHASE="FRESH_EXACT_READ_AFTER_ALL_EXTERNALS_REMOVED"
    gone=(*material.values(),old,revision,second_source,verdict_file,cap)
    for i,p in enumerate(gone): p.rename(moved/("moved-"+str(i)+".bin"))
    need(all(not os.path.lexists(p) for p in gone),"EXTERNAL_ROLE_AND_TASK_PATHS_GONE")
    before=capture(root)
    for explicit,which,packet in ((False,"REVISION",new_packet),(True,"ORIGINAL",base_packet)):
        reopen=open_keep(personal,identity,explicit)
        p=launch(launcher,*reopen,cwd=cwd)
        item=exact_proc(p,0)
        need(item=={"status":"LOCAL_VERIFY_RESULT_OPENED","project_id":identity,
                    "current":"REVISION","selected":which,"draft":packet,"result":kept}
             and canonical(item["result"])+b"\n"==raw,"EXACT_REOPEN_FULL_VERDICT_AND_REQUESTED_DRAFT")
        read_only_open(launcher,cwd,reopen,p.stdout,gone)
    PHASE="MINIMAL_CONTINUATION_WITH_EXACT_BOUND_CURRENT"
    def preview_args(folder, pid, pin):
        return open_keep(folder,pid)+["--continuation-preview","--expected-binding-sha256",pin]
    need(second_result["status"]==kept["status"],"SAME_VERDICT_DISTINCT_BINDINGS")
    second_full=exact_proc(launch(launcher,*open_keep(second,second_id),cwd=cwd),0)
    second_instruction=base64.b64decode(second_full["draft"]["instruction_request"]["original_b64"],validate=True)
    need(b"OMIT_119_SYNTHETIC_DECOY." in second_instruction,"DECOY_PRESENT_IN_FULL_OPEN")
    for folder,pid,pin in ((personal,identity,binding),(second,second_id,second_binding)):
        args_119=preview_args(folder,pid,pin)
        p=launch(launcher,*args_119,cwd=cwd)
        expected={"schema":"DF-LOCAL-CONTINUATION-PREVIEW/1","status":"LOCAL_PREVIEW_ONLY",
                  "current":"REVISION","binding_sha256":pin,"draft_status":"UNSENT",
                  "local_verdict":"LOCAL_CANDIDATE_MATCHED","origin":"UNVERIFIED",
                  "verification_scope":"BOUNDED_LOCAL_INTEGER_CASES","task_completion":"UNKNOWN"}
        need(exact_proc(p,0)==expected and p.stdout==canonical(expected)+b"\n"
             and b"OMIT_119_SYNTHETIC_DECOY." not in p.stdout,
             "EXACT_MINIMAL_PROJECTION_NO_TASK_TEXT_OR_IDS")
        read_only_open(launcher,cwd,args_119,p.stdout,gone)
    PHASE="EXPLICIT_ONLY_CONFIRMED_CURRENT_INTENT"
    opt=["--include-confirmed-intent"]
    typed_args=[*preview_args(second,second_id,second_binding),*opt]
    typed=launch(launcher,*typed_args,cwd=cwd)
    want={**expected,"schema":"DF-LOCAL-CONTINUATION-INTENT-PREVIEW/1",
          "intent":[{"role":"goal","text":"Refile café envelopes in shelf 108."},
                    {"role":"confirmed","text":"Retain folder 15."},
                    {"role":"confirmed","text":"Keep the original order."}]}
    need(exact_proc(typed,0)==want and typed.stdout==canonical(want)+b"\n"
         and b"OMIT_119_SYNTHETIC_DECOY." not in typed.stdout,"EXACT_CONFIRMED_ONLY_CURRENT_UTF8")
    read_only_open(launcher,cwd,typed_args,typed.stdout,gone)
    observer = None
    if a.sdk_home is not None:
        PHASE="LOCAL_MCP_STDIO_INSTALLED_WITNESS"
        import importlib.util
        bridge_file = a.sdk_home.parent / ("local_mcpb_host_preview_128.py"
                        if os.environ.get("GITHUB_REF") in (_128_REF,_129_REF,_131_REF) else "local_mcp_preview_126.py")
        spec = importlib.util.spec_from_file_location("_df_mcp126",bridge_file)
        bridge = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bridge)
        try:
            if os.environ.get("GITHUB_REF") in (_128_REF,_129_REF,_131_REF):
                observer = bridge.exercise(a.sdk_home,launcher,second,second_id,cwd,typed.stdout,second_prior,binding,
                                make_private=lambda p: private(p,sid),observer_prepare=a.observer_dir is not None)
                if a.observer_dir is not None:
                    observer_file = a.sdk_home.parent/"local_observation_131.py"
                    obs_spec = importlib.util.spec_from_file_location("_df131_fixture",observer_file)
                    obs_module = importlib.util.module_from_spec(obs_spec)
                    obs_spec.loader.exec_module(obs_module)
                    obs_module.verify_access_denials(a.observer_dir)
                    observer["candidate_sid"]=sid
            else:
                bridge.exercise(a.sdk_home,launcher,second,second_id,cwd,typed.stdout,second_prior,binding)
        except Exception as exc:
            code = getattr(exc, "code", None)
            allowed = ("DF128_SERVER_ENV","DF128_SERVER_DESCRIPTOR","DF128_SERVER_SDK","DF128_SERVER_STDIO",
                       "DF128_CLIENT_SDK","DF128_CLIENT_SESSION","DF128_CLIENT_INIT","DF128_CLIENT_LIST",
                       "DF128_CALL_OTHER_BINDING","DF128_CALL_STALE_BINDING","DF128_CALL_OTHER_SELECTOR",
                       "DF128_CALL_CURRENT","DF128_CI_ENV","DF128_SCHEMA_PIN","DF128_PRIVATE_STAGE",
                       "DF128_MANIFEST_RESOLVE","DF128_MANIFEST_NEGATIVES","DF128_DESCRIPTOR","DF128_CLEANUP",
                       "DF129_CONFIG_NEGATIVES","DF129_WRONG_PIN_HOST","DF129_CONFIG_RESOLUTION")
            raise Hold(code if code in allowed else "MCP_STDIO_WITNESS_FAILED") from None
    for denied in ([*preview_args(second,second_id,second_prior),*opt],
                   [*preview_args(personal,identity,binding),*opt],
                   [*preview_args(personal,identity,prior),*opt],
                   [*preview_args(second,second_id,binding),*opt],
                   [*preview_args(second,second_id,second_binding),*opt,*opt],
                   [*open_keep(second,second_id),*opt],
                   [*open_keep(second,second_id),*opt,"--continuation-preview",
                    "--expected-binding-sha256",second_binding]):
        keep_hold(launch(launcher,*denied,cwd=cwd))
    for rejected in (preview_args(personal,identity,prior),preview_args(personal,identity,second_binding),
                     preview_args(second,second_id,binding),preview_args(personal,peer,binding),
                     preview_args(personal,identity,binding)+["--original"],
                     open_keep(personal,identity)+["--continuation-preview"],
                     preview_args(personal,identity,"x"*64),
                     open_keep(personal,identity)+["--expected-binding-sha256",binding]):
        keep_hold(launch(launcher,*rejected,cwd=cwd))
    need(capture(root)==before and capture(work)==baseline[1],"NO_WRITES_DURING_REOPEN")

    PHASE="COPIED_AND_CORRUPT_RESULT_FAIL_CLOSED"
    foreign=put(other/KEEP_LEAF,(personal/KEEP_LEAF).read_bytes())
    before=capture(root)
    keep_hold(launch(launcher,*open_keep(other,peer),cwd=cwd))
    keep_hold(launch(launcher,*open_keep(other,peer,True),cwd=cwd))
    need(capture(root)==before,"COPIED_STATE_NOT_CHANGED")
    foreign.write_bytes(b"not a result envelope")
    before=capture(root)
    keep_hold(launch(launcher,*open_keep(other,peer),cwd=cwd))
    keep_hold(launch(launcher,*open_keep(other,peer,True),cwd=cwd))
    need(capture(root)==before and not list(cwd.iterdir()) and checkout_unavailable(a.checkout_probe),
         "CORRUPT_STATE_NOT_CHANGED")
    return {"status":"DF120_INSTALLED_LOCAL_VERIFY_RESULT_PASS","ordinary":True,"source_free":True,
            "external_verify_before_run":True,"observed_eligible_writes_only":True,
            "one_local_result_kept_after_live_confirmation":True,"full_result_and_drafts_read_after_inputs_gone":True,
            "exact_minimal_current_preview":True,"preview_stale_mixed_binding_refused":True,
            "local_mcp_stdio_witness":a.sdk_home is not None and observer is None,
            "mcpb_operator_config_witness":a.sdk_home is not None and os.environ.get("GITHUB_REF") == _129_REF,
            "mcpb_host_launch_contract":a.sdk_home is not None and os.environ.get("GITHUB_REF") in (_128_REF,_129_REF,_131_REF),
            "exact_opt_in_confirmed_intent":True,"opt_in_path_and_wrong_binding_refused":True,
            "no_reevaluation_python_paths_audited":True,"legacy_082_and_063_refused":True,
            "decline_duplicate_wrong_stale_unsafe_copied_corrupt_denied":True,"formal_acceptance":False,
            "bundle_sha256":a.sha256,"installer_sha256":a.installer_sha256,
            **({"observation_fixture":observer} if observer is not None else {})}


_KIT_PRODUCT = "f093d91864749e90d5b3dc18db8f66a81e12070f"
_KIT_INNER = "c899fde598dcc5609d60ea62f9f678e90ed095da08be097f3aa9f86ab3761982"
_KIT_INSTALLER = "6233f43079b21cabab3c4b70ca3216252776df4848cfea5ac1b263fa2daec3ba"
_KIT_REF = "refs/heads/work/w14-fixed-offline-delivery-kit-121"
_131_REF = "refs/heads/work/w11-local-occurrence-observation-witness-131"
_129_REF = "refs/heads/work/w09-host-selection-config-witness-129"
_128_REF = "refs/heads/work/w09-local-host-launch-contract-128"
_126_REF = "refs/heads/work/w09-local-mcp-preview-witness-126"
_126_KIT_SOURCE = "f3bd250f1f440b1e274ad7f7c9fc42ce90a7bf95"
_126_OUTER = "9ff31dee7aebfc323ec675e5ac62184e49f168d2896b6da0f35417333449864e"


def kit_inputs(a):
    # Round 112 fixed-member consumer, reused without generic ZIP extraction.
    from io import BytesIO
    limits = {"INSTALL.md": 65536, "bundle_installer.py": 262144,
              "distillflow-product.zip": BOUND, "kit-manifest.json": 16384}
    need(a.kit.is_absolute() and re.fullmatch(r"[0-9a-f]{64}", a.outer_sha256 or "")
         and a.sha256 == _KIT_INNER and a.installer_sha256 == _KIT_INSTALLER
         and a.candidate_commit == _KIT_PRODUCT and a.installer is None and a.bundle is None,
         "KIT_EXACT_INPUTS")
    need(0 < plain(a.kit).st_size <= 34 * 1024 * 1024,"KIT_BOUND")
    regression126 = os.environ.get("GITHUB_REF") in (_126_REF,_128_REF,_129_REF,_131_REF)
    need(not regression126 or a.outer_sha256 == _126_OUTER,"MCP_FIXED_121_KIT")
    raw = a.kit.read_bytes()
    need(0 < len(raw) <= 34 * 1024 * 1024 and sha(raw) == a.outer_sha256,"KIT_OUTER_PIN")
    with zipfile.ZipFile(BytesIO(raw)) as z:
        infos = z.infolist()
        need(len(infos) == 4 and {info.filename for info in infos} == limits.keys(),"KIT_MEMBER_SET")
        need(all(not i.is_dir() and i.create_system == 3 and stat.S_ISREG(i.external_attr >> 16)
                 and i.compress_type == zipfile.ZIP_STORED and 0 < i.file_size <= limits[i.filename]
                 and not i.flag_bits & 1 for i in infos),"KIT_MEMBER_TYPES")
        data = {i.filename: z.read(i) for i in infos}
        need(all(len(data[i.filename]) == i.file_size for i in infos),"KIT_MEMBER_LENGTH")
    need(sha(data["distillflow-product.zip"]) == _KIT_INNER
         and sha(data["bundle_installer.py"]) == _KIT_INSTALLER,"KIT_CONSTITUENT_PINS")
    manifest = row(data["kit-manifest.json"])
    stock = {name: {"bytes": len(body), "sha256": sha(body)} for name, body in data.items()
             if name != "kit-manifest.json"}
    need(manifest.keys() == {"schema","candidate_commit","candidate_tree","package_label","inner_sha256",
                            "kit_source_commit","members"}
         and manifest["schema"] == "DF-PERSONAL-CLOUD-INSTALL-KIT/1"
         and manifest["candidate_commit"] == _KIT_PRODUCT
         and manifest["kit_source_commit"] == (_126_KIT_SOURCE if regression126 else os.environ["GITHUB_SHA"])
         and manifest["package_label"] == a.package_label and manifest["inner_sha256"] == _KIT_INNER
         and manifest["members"] == stock,"KIT_MANIFEST")
    guide = data["INSTALL.md"].decode("utf-8")
    need(_KIT_PRODUCT in guide and "--include-confirmed-intent" in guide,"KIT_GUIDE")
    with zipfile.ZipFile(BytesIO(data["distillflow-product.zip"])) as z:
        provenance = row(z.read(INERT))
    need(provenance["candidate_commit"] == _KIT_PRODUCT
         and provenance["candidate_tree"] == manifest["candidate_tree"],"KIT_TREE")
    staged = a.scratch / "kit"
    staged.mkdir(mode=0o700)
    a.bundle = put(staged / "distillflow-product.zip", data["distillflow-product.zip"])
    a.installer = put(staged / "bundle_installer.py", data["bundle_installer.py"])
    return {"outer_sha256": a.outer_sha256,"outer_bytes": len(raw),"kit_members": len(infos),
            "guide_sha256": stock["INSTALL.md"]["sha256"],"verified_kit_before_install": True}
 
 
def exercise(a):
    global PHASE
    PHASE = "HOST_SCOPE"
    regression126 = os.environ.get("GITHUB_REF") in (_126_REF,_128_REF,_129_REF,_131_REF)
    need((a.sdk_home is not None) == (regression126 and os.name == "nt"),"MCP_TEST_SCOPE")
    need((a.observer_dir is not None) == (os.environ.get("GITHUB_REF") == _131_REF and os.name == "nt"),
         "OBSERVATION_TEST_SCOPE")
    need(os.environ.get("GITHUB_ACTIONS") == "true" and
         os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted" and
         os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow" and
         os.environ.get("GITHUB_EVENT_NAME") == "push" and
         ((a.kit is None and a.outer_sha256 is None
           and os.environ.get("GITHUB_REF") == "refs/heads/work/w09-installed-local-confirmed-intent-preview-120"
           and os.environ.get("GITHUB_SHA") == a.candidate_commit)
          or (a.kit is not None and os.environ.get("GITHUB_REF") in (_KIT_REF,_126_REF,_128_REF,_129_REF,_131_REF)
              and re.fullmatch(r"[0-9a-f]{40}",os.environ.get("GITHUB_SHA","")))), "HOST_SCOPE")
    need(all(re.fullmatch(r"[0-9a-f]{64}", x) for x in (a.sha256,a.installer_sha256)) and
         re.fullmatch(r"[0-9a-f]{40}", a.candidate_commit) and
         a.package_label == "distillflow-personal-cloud@0.91.0", "FIXED_INPUT")
    if os.name == "nt":
        need(ctypes.windll.shell32.IsUserAnAdmin() == 0,"ORDINARY_REQUIRED")
    else:
        need(sys.platform.startswith("linux") and os.geteuid() != 0,"ORDINARY_REQUIRED")
    need(all(path.is_absolute() for path in (a.scratch,a.checkout_probe))
         and checkout_unavailable(a.checkout_probe),
         "CHECKOUT_REACHABLE")
    plain(a.scratch,directory=True)
    if os.name != "nt":
        st = a.scratch.stat()
        need(st.st_uid == os.geteuid() and stat.S_IMODE(st.st_mode) == 0o700,"SCRATCH_PRIVATE")
    package = kit_inputs(a) if a.kit is not None else {}
    need(a.installer is not None and a.bundle is not None and a.installer.is_absolute() and a.bundle.is_absolute(),
         "STAGED_PATHS")
    need(0 < plain(a.installer).st_size <= 262144 and sha(a.installer.read_bytes()) == a.installer_sha256
         and 0 < plain(a.bundle).st_size <= BOUND and sha(a.bundle.read_bytes()) == a.sha256,
         "STAGED_PINS")
    PHASE = "EXTERNAL_EXPECTATION"
    with zipfile.ZipFile(a.bundle) as z:
        expected = row(z.read(MANIFEST))
        member_files = set(expected["files"])
        need(INERT in member_files and len(member_files) <= 1024 and set(z.namelist()) ==
             member_files | {MANIFEST}, "ARCHIVE_FILE_SET")
        need(row(z.read(INERT)).get("candidate_commit") == a.candidate_commit, "ARCHIVE_PROVENANCE")
    need(expected["id"]+"@"+expected["version"] == a.package_label,"ARCHIVE_LABEL")
    dirs = set()
    for name in member_files:
        dirs.update(p.as_posix() for p in PurePosixPath(name).parents if p != PurePosixPath("."))
    match = {"status":"INSTALLED_TREE_MATCH","scope":"PINNED_PACKAGE_TREE_AT_CHECK_TIME",
             "sha256":a.sha256,"workspace_relative_path":a.package_label,
             "file_count":len(member_files)+1,"directory_count":len(dirs)}

    PHASE="EXTERNAL_VERIFY_BEFORE_TARGET"
    work,target=create_workspace(a.scratch,"install",a)
    need(target not in a.installer.parents,"EXTERNAL_TRUSTED_LAUNCHER")
    verify(a,work,success=match)
    launcher=target/"preview"/"launch.py"
    if os.name=="nt":
        return {**windows_exercise(a,launcher,work), **package}
    PHASE="LINUX_REFUSES_LOCAL_KEEP_ENTRY"
    root=a.scratch/"private"
    root.mkdir(mode=0o700)
    identity="3c532e4f-abc2-40dc-a129-7fa2efe2b2eb"
    fixture=put(a.scratch/"fixture.txt",MATERIAL_SOURCE)
    roles=dict.fromkeys(ROLES,fixture)
    pins=dict.fromkeys(ROLES,sha(MATERIAL_SOURCE))
    before=capture(a.scratch)
    for opts in (open_keep(root,identity),open_keep(root,identity,True),
                 open_keep(root,identity)+["--continuation-preview","--expected-binding-sha256","0"*64],
                 open_keep(root,identity)+["--continuation-preview","--expected-binding-sha256","0"*64,
                                           "--include-confirmed-intent"],
                 keep_options(root,identity,"0"*64,roles,pins)):
        keep_hold(launch(launcher,*opts,cwd=a.scratch))
    need(capture(a.scratch)==before,"LINUX_SCOPE_UNCHANGED")
    return {"status":"DF120_LINUX_REFUSAL_PASS","ordinary":True,"source_free":True,
            "external_verify_before_run":True,"not_supported":"WINDOWS_ONLY",
            "observed_workspace_unchanged":True,"bundle_sha256":a.sha256,"installer_sha256":a.installer_sha256,
            **package}


def main():
    p=argparse.ArgumentParser(allow_abbrev=False)
    for name in ("installer","bundle","kit"):
        p.add_argument("--"+name,type=Path)
    p.add_argument("--outer-sha256")
    p.add_argument("--sdk-home",type=Path)
    p.add_argument("--observer-dir",type=Path)
    for name in ("scratch","checkout-probe"):
        p.add_argument("--"+name,type=Path,required=True)
    for name in ("sha256","installer-sha256","package-label","candidate-commit"):
        p.add_argument("--"+name,required=True)
    a=p.parse_args()
    try:
        proof = exercise(a)
    except (Hold,OSError,ValueError,KeyError,TypeError,RuntimeError,subprocess.SubprocessError,zipfile.BadZipFile) as e:
        detail = str(e) if isinstance(e,Hold) else type(e).__name__
        code = getattr(e,"winerror",None) or getattr(e,"errno",None) or 0
        print(f"DF120_HOLD:{PHASE}:{detail}:{FAULT}:{code:d}",file=sys.stderr)
        return 2
    print(json.dumps(proof,sort_keys=True,separators=(",",":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
