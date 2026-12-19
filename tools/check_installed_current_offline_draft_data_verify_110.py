"""110 hosted witness: actual current local original/revision bound pure-data verification."""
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


def windows_exercise(a,launcher,work):
    global PHASE
    import base64
    root=a.scratch/"verify-proof"
    root.mkdir()
    selected,material_dir,caller,moved=(root/n for n in ("selected","materials","caller","moved"))
    for p in (selected,material_dir,caller,moved): p.mkdir()
    sid=current_windows_sid(root)
    pa,pb=(root/n for n in ("private-a","private-b"))
    for p in (pa,pb): private(p,sid)
    old=put(selected/"first.txt",GUIDE_TASK)
    corrected=put(selected/"revised.txt",EDIT)
    old_wire,old_packet=byte_oracle(launcher,caller,old,GUIDE_TASK)
    new_wire,new_packet=byte_oracle(launcher,caller,corrected,EDIT)
    old_caps=put(selected/"prior-original-capsule.json",old_wire)
    new_caps=put(selected/"prior-revised-capsule.json",new_wire)
    PHASE="ACTUAL_EXTERNAL_LEGACY_093_ORACLE"
    materials={}
    for code,last in ((0,-2),(3,-1)):
        pattern={"schema":"DF-INTEGER-REVIEW/1","target":"tally","signature":["n"],
                 "cases":[{"inputs":[3],"expected":5},{"inputs":[-4],"expected":last}]}
        policy=put(material_dir/("policy-"+str(code)+".json"),canonical(pattern)+b"\n")
        if not materials:
            baseline=put(material_dir/"integer-source.txt",MATERIAL_SOURCE)
            proposal=put(material_dir/"proposal.json",canonical({"before":"n + 7","after":"n + 2"})+b"\n")
        paths=dict(zip(ROLES,(baseline,proposal,policy)))
        materials[code]=(paths,{role:sha(path.read_bytes()) for role,path in paths.items()})
    expected={}
    for capsule,packet,code in ((old_caps,old_packet,0),(new_caps,new_packet,3)):
        material,pins=materials[code]
        bind={"domain":"DF-TASK-BOUND-INTEGER-REVIEW/1","task_source_sha256":packet["selected_sha256"],
              "task_request_sha256":packet["instruction_request"]["sha256"],
              "verification_roles":[[role,pins[role]] for role in ROLES]}
        independent=sha(canonical(bind))
        caps=["--draft-capsule",str(capsule),"--draft-capsule-sha256",sha(capsule.read_bytes())]
        pv=exact_proc(launch(launcher,"integer-data-review","--binding-preview",*caps,
                              *role_args(material,pins),cwd=caller),0)
        need(pv["binding"]==bind and pv["binding_sha256"]==independent,"LEGACY_093_BINDING_MATCH")
        paths=[x for role in ROLES for x in ("--"+role,str(material[role]))]
        answer=exact_proc(launch(launcher,"integer-data-review","--bound-evaluate",*caps,
                                 *role_args(material,pins),"--expected-binding-sha256",independent,*paths,cwd=caller),code)
        want="CANDIDATE_MATCHED" if code==0 else "CANDIDATE_MISMATCH"
        need(answer["status"]==want and answer["cases"]==case_rows(-2 if code==0 else -1),"LEGACY_093_PURE_DATA_ORACLE")
        expected[code]={"cases":answer["cases"],"baseline_totals":answer["baseline"]["totals"],
                        "candidate_totals":answer["candidate"]["totals"]}

    PHASE="REAL_GUIDED_ORIGINAL_AND_REVIEWED_REVISION"
    original= row(base64.b64decode(old_packet["instruction_request"]["original_b64"],validate=True))
    ia=staged_guided(launcher,caller,pa,old,original)
    ib=staged_guided(launcher,caller,pb,old,original)
    need(ia!=ib,"DISTINCT_PROJECTS")
    material,pins=materials[0]
    # Preserve a current-original binding on A before the later real revision.
    preview_args=[*new_args("--binding-preview",pa,ia),*role_args(material,pins)]
    previous=exact_proc(launch(launcher,*preview_args,cwd=caller),0)
    corrected_pin=sha(EDIT)
    report,_=accepted_review(launcher,caller,pa,ia,corrected,corrected_pin)
    retained_args=revise_args(V2,pa,ia,corrected,corrected_pin,sha(report))
    _,saved=retain_with_decision(launcher,caller,retained_args,ia,corrected_pin,sha(report),
                                  lambda text:text,accepted_save=True)
    need(saved["status"]=="LOCAL_DRAFT_REVISION_RETAINED" and saved["draft_sha256"]==sha(new_wire),
         "108_REAL_CURRENT_REVISION")
    for path in (old,corrected,old_caps,new_caps): path.rename(moved/path.name)
    need(all(not os.path.lexists(x) for x in (old,corrected,old_caps,new_caps)),"NO_OLD_LOCAL_SOURCE_OR_CAPSULES")

    PHASE="FRESH_NATIVE_MATCH_AND_MISMATCH"
    before=capture(root)
    before_install=capture(work)
    result_wires={}
    bindings={}
    for project,identity,version,code in ((pb,ib,"ORIGINAL",0),(pa,ia,"REVISION",3)):
        material,pins=materials[code]
        pv=exact_proc(launch(launcher,*new_args("--binding-preview",project,identity),
                            *role_args(material,pins),cwd=caller),0)
        the_pin=pv.get("binding_sha256")
        main={"project_id":identity,"current":version,"scope":SCOPE,"origin":"UNVERIFIED",
              "binding_sha256":the_pin,**dict.fromkeys(SAFETY,False)}
        need(type(the_pin) is str and re.fullmatch(r"[0-9a-f]{64}",the_pin)
             and pv==dict(main,status="LOCAL_BINDING_PREVIEW",schema="DF-LOCAL-OFFLINE-DRAFT-DATA-BINDING/1"),
             "LOCAL_PREVIEW_NO_PORTABLE_AUTHORITY")
        base_args=[*new_args("--bound-evaluate",project,identity)]
        args=[*base_args,"--expected-binding-sha256",the_pin,*role_args(material,pins,True)]
        process=launch(launcher,*args,cwd=caller)
        got=exact_proc(process,code)
        wanted="LOCAL_CANDIDATE_MATCHED" if code==0 else "LOCAL_CANDIDATE_MISMATCH"
        need(got==dict(main,status=wanted,schema="DF-LOCAL-OFFLINE-DRAFT-DATA-RESULT/1",
                       comparison=expected[code]),"SAME_ACTUAL_CASES_NEW_NONAUTHORITY_SCHEMA")
        bindings[code]=the_pin
        result_wires[code]=process.stdout
    need(capture(root)==before and capture(work)==before_install,"NATIVE_VERIFY_READ_ONLY")
    PHASE="CROSS_PROJECT_STALE_ROLE_AND_MANAGED_REFUSALS"
    material,pins=materials[0]
    new_on_a=exact_proc(launch(launcher,*preview_args,cwd=caller),0)["binding_sha256"]
    old_on_a=previous["binding_sha256"]
    need(len({bindings[0],bindings[3],new_on_a,old_on_a})==4,"DISTINCT_PROJECT_AND_STALE_CURRENT_BINDINGS")
    a_eval=new_args("--bound-evaluate",pa,ia)
    b_eval=new_args("--bound-evaluate",pb,ib)
    for head,pin,roles in ((a_eval,old_on_a,role_args(material,pins,True)),
                           (a_eval,bindings[0],role_args(material,pins,True)),
                           (new_args("--bound-evaluate",pa,ib),bindings[0],role_args(material,pins,True)),
                           (b_eval,bindings[0],role_args(material,dict(pins,policy=pins["proposal"]),True))):
        denied_current(launch(launcher,*head,"--expected-binding-sha256",pin,*roles,cwd=caller))
    need(capture(root)==before,"STALE_WRONG_PROJECT_ROLE_REFUSALS_READ_ONLY")
    managed=root/"managed-input"
    managed.mkdir()
    (managed/".distillflow").mkdir()
    forbidden=put(managed/"otherwise-valid-policy.json",material["policy"].read_bytes())
    before=capture(root)
    denied_current(launch(launcher,*b_eval,"--expected-binding-sha256",bindings[0],
                          *role_args(dict(material,policy=forbidden),pins,True),cwd=caller))
    need(capture(root)==before,"NEGATIVE_VERIFY_READ_ONLY")

    PHASE="OLD_READBACK_AND_ADOPTION_REFUSE_LOCAL_RESULT"
    outputs=root/"witness-oracles"
    outputs.mkdir()
    result=put(outputs/"non-authority-local.json",result_wires[0])
    separate_cap=put(outputs/"separate-063-control.json",old_wire)
    separate_revision=put(outputs/"separate-063-revision.txt",EDIT)
    before=capture(root)
    legacy=launch(launcher,"task-bound-verdict-readback","--file",result,"--expected-sha256",sha(result_wires[0]),cwd=caller)
    need(legacy.returncode==2 and legacy.stdout==b"" and
         legacy.stderr.rstrip(b"\r\n")==b"TASK_BOUND_VERDICT_READBACK_UNAVAILABLE","OLD_082_REFUSES_LOCAL")
    ask=["task-intent-review","--draft-capsule",str(separate_cap),"--draft-capsule-sha256",sha(old_wire),
         "--revised-source",str(separate_revision),"--revised-source-sha256",sha(EDIT)]
    eligible=launch(launcher,*ask,cwd=caller)
    need(exact_proc(eligible,0)["status"]=="INTENT_CHANGE_REVIEW","OLD_063_REVIEW_CONTROL")
    authentic=exact_proc(launch(launcher,*ask,"--use-reviewed-sha256",sha(eligible.stdout),cwd=caller),0)
    need(authentic["status"]=="UNSENT","OLD_063_ADOPTION_CONTROL")
    denied=exact_proc(launch(launcher,*ask,"--use-reviewed-sha256",sha(result_wires[0]),cwd=caller),2)
    need(denied=={"status":"HOLD","reason":"TASK_INTENT_REVIEW_UNAVAILABLE",**dict.fromkeys(SAFETY,False)},
         "OLD_063_REFUSES_LOCAL")
    need(capture(root)==before and capture(work)==before_install and not list(caller.iterdir())
         and checkout_unavailable(a.checkout_probe),"FINAL_SCOPE")
    return {"status":"DF110_INSTALLED_CURRENT_OFFLINE_DRAFT_DATA_VERIFY_PASS","ordinary":True,"source_free":True,
            "external_verify_before_run":True,"observed_eligible_writes_only":True,
            "real_109_original_and_108_revision":True,"match_and_mismatch_match_093_cases":True,
            "cross_project_stale_role_managed_denied":True,"old_082_and_063_reject_local_result":True,
            "no_legacy_authority_scope":True,"formal_acceptance":False,
            "bundle_sha256":a.sha256,"installer_sha256":a.installer_sha256}


def exercise(a):
    global PHASE
    PHASE = "HOST_SCOPE"
    need(os.environ.get("GITHUB_ACTIONS") == "true" and
         os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted" and
         os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow" and
         os.environ.get("GITHUB_EVENT_NAME") == "push" and
         os.environ.get("GITHUB_REF") == "refs/heads/work/w11-current-offline-draft-data-verify-110" and
         os.environ.get("GITHUB_SHA") == a.candidate_commit, "HOST_SCOPE")
    need(all(re.fullmatch(r"[0-9a-f]{64}", x) for x in (a.sha256,a.installer_sha256)) and
         re.fullmatch(r"[0-9a-f]{40}", a.candidate_commit) and
         a.package_label == "distillflow-personal-cloud@0.88.0", "FIXED_INPUT")
    if os.name == "nt":
        need(ctypes.windll.shell32.IsUserAnAdmin() == 0,"ORDINARY_REQUIRED")
    else:
        need(sys.platform.startswith("linux") and os.geteuid() != 0,"ORDINARY_REQUIRED")
    need(all(path.is_absolute() for path in
         (a.installer,a.bundle,a.scratch,a.checkout_probe)) and checkout_unavailable(a.checkout_probe),
         "CHECKOUT_REACHABLE")
    plain(a.scratch,directory=True)
    if os.name != "nt":
        st = a.scratch.stat()
        need(st.st_uid == os.geteuid() and stat.S_IMODE(st.st_mode) == 0o700,"SCRATCH_PRIVATE")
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
        return windows_exercise(a,launcher,work)
    PHASE="LINUX_REFUSES_CURRENT_ENTRY"
    root=a.scratch/"private"
    root.mkdir(mode=0o700)
    identity="3c532e4f-abc2-40dc-a129-7fa2efe2b2eb"
    f=put(a.scratch/"fixture.txt",MATERIAL_SOURCE)
    roles=dict.fromkeys(ROLES,f)
    pins=dict.fromkeys(ROLES,sha(MATERIAL_SOURCE))
    before=capture(a.scratch)
    denied_current(launch(launcher,*new_args("--binding-preview",root,identity),*role_args(roles,pins),cwd=a.scratch))
    denied_current(launch(launcher,*new_args("--bound-evaluate",root,identity),
                          "--expected-binding-sha256","0"*64,*role_args(roles,pins,True),cwd=a.scratch))
    need(capture(a.scratch)==before,"LINUX_SCOPE_UNCHANGED")
    return {"status":"DF110_LINUX_REFUSAL_PASS","ordinary":True,"source_free":True,
            "external_verify_before_run":True,"not_supported":"WINDOWS_ONLY",
            "observed_workspace_unchanged":True,"bundle_sha256":a.sha256,"installer_sha256":a.installer_sha256}


def main():
    p=argparse.ArgumentParser(allow_abbrev=False)
    for name in ("installer","bundle","scratch","checkout-probe"):
        p.add_argument("--"+name,type=Path,required=True)
    for name in ("sha256","installer-sha256","package-label","candidate-commit"):
        p.add_argument("--"+name,required=True)
    a=p.parse_args()
    try:
        proof = exercise(a)
    except (Hold,OSError,ValueError,KeyError,TypeError,RuntimeError,subprocess.SubprocessError,zipfile.BadZipFile) as e:
        detail = str(e) if isinstance(e,Hold) else type(e).__name__
        code = getattr(e,"winerror",None) or getattr(e,"errno",None) or 0
        print(f"DF110_HOLD:{PHASE}:{detail}:{FAULT}:{code:d}",file=sys.stderr)
        return 2
    print(json.dumps(proof,sort_keys=True,separators=(",",":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
