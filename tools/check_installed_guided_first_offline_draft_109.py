"""109 hosted witness: real guided create then first offline draft retain."""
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


def windows_exercise(a,launcher,work):
    global PHASE
    import base64
    PHASE="ACTUAL_056_058_ORACLES_NO_INTERMEDIATE_FILES"
    root=a.scratch/"guided-witness"
    root.mkdir()
    picked,caller,fresh,moved=(root/n for n in ("picked","caller","fresh","moved"))
    for p in (picked,caller,fresh,moved): p.mkdir()
    before_install=capture(work)
    body=(b"Goal: Reconcile lighthouse envelope cards.\r\n"
          b"Requirement: Keep /public/signal and list 31 ms.\r\n"
          b"Inference: Treat the turquoise sleeve as a note.\r\n")
    source=put(picked/"public-task.txt",body)
    pin=sha(body)
    wire,native=byte_oracle(launcher,caller,source,body)
    req=native["instruction_request"]
    preview=row(base64.b64decode(req["original_b64"],validate=True))
    need({p.name for p in picked.iterdir()}=={source.name},"NO_INTERMEDIATE_CAPSULE_ON_DISK")
    sid=current_windows_sid(root)
    pos,decline,stop,replay,drift,occupied,raced,unsafe=(root/n for n in (
        "positive","decline-create","cancel-save","phase-mismatch","source-changes","occupied-at-start",
        "occupied-at-save","unsafe-root"))
    for p in (pos,decline,stop,replay,drift,occupied,raced): private(p,sid)
    private(unsafe,sid,unsafe=True)
    marked=root/"marked-root"
    marked.mkdir()
    (marked/".distillflow").mkdir()
    managed=marked/"otherwise-private"
    private(managed,sid)
    alt=put(picked/"separate-drift-source.txt",body)
    ambiguous=put(picked/"ambiguous.txt",b"Goal: Review labels.\r\nConflict: Which labels?\r\n")
    put(occupied/"existing.txt",b"occupied synthetic witness")
    monitored=(root,work)

    PHASE="WRONG_SOURCE_CONFLICT_UNSAFE_AND_OCCUPIED_BEFORE_CREATE"
    for args in (options(decline,source,"0"*64),options(decline,ambiguous,sha(ambiguous.read_bytes())),
                 options(unsafe,source,pin),options(managed,source,pin),options(occupied,source,pin)):
        rejects(launcher,caller,monitored,*args)
    PHASE="CREATE_DECLINED_NO_PRODUCT_WRITES"
    before=capture(root)
    with Guided(launcher,caller,options(decline,source,pin)) as flow:
        prompt(flow.read(),"CONFIRM_CREATE")
        check_stopped(flow)
    need(capture(root)==before and not list(decline.iterdir()),"CREATION_DECLINE_NO_WRITES")

    PHASE="SAVE_DECLINED_ONLY_CONFIRMED_PROJECT_MARKER"
    with Guided(launcher,caller,options(stop,source,pin)) as flow:
        canceled,_,_=create_then_preview(flow,stop,preview)
        before=capture(root)
        check_stopped(flow,canceled)
    need(capture(root)==before and {p.name for p in stop.iterdir()}=={PROJECT_FILE},"SAVE_CANCEL_ONLY_MARKER")

    PHASE="CREATE_CHALLENGE_NOT_VALID_ON_SAVE"
    with Guided(launcher,caller,options(replay,source,pin)) as flow:
        rejected,create,_=create_then_preview(flow,replay,preview)
        before=capture(root)
        flow.send("CONFIRM SAVE "+create)
        check_stopped(flow,rejected)
    need(capture(root)==before and {p.name for p in replay.iterdir()}=={PROJECT_FILE},
         "CREATE_CHALLENGE_CANNOT_AUTHORIZE_SAVE")

    PHASE="SOURCE_BECOMES_STALE_DURING_SAVE_DECISION"
    with Guided(launcher,caller,options(drift,alt,pin)) as flow:
        refused,_,save=create_then_preview(flow,drift,preview)
        alt.write_bytes(body+b"Suggestion: The synthetic cover changed.\r\n")
        before=capture(root)
        flow.send("CONFIRM SAVE "+save)
        check_stopped(flow,refused)
    need(capture(root)==before and {p.name for p in drift.iterdir()}=={PROJECT_FILE},
         "NO_SAVE_AFTER_SOURCE_DIGEST_CHANGED")

    PHASE="TARGET_BECOMES_OCCUPIED_DURING_SAVE_DECISION"
    with Guided(launcher,caller,options(raced,source,pin)) as flow:
        refused,_,save=create_then_preview(flow,raced,preview)
        put(raced/DRAFT_FILE,b"reserved synthetic occupancy")
        before=capture(root)
        flow.send("CONFIRM SAVE "+save)
        check_stopped(flow,refused)
    need(capture(root)==before and {p.name for p in raced.iterdir()}=={PROJECT_FILE,DRAFT_FILE},
         "NO_OVERWRITE_OF_OCCUPIED_TARGET")

    PHASE="EXPLICIT_CREATE_REAL_PREVIEW_EXPLICIT_SAVE"
    before_create=capture(root)
    with Guided(launcher,caller,options(pos,source,pin)) as flow:
        def still_empty():
            need(capture(root)==before_create,"GUIDED_SURFACE_DID_NOT_PREWRITE")
        identity,_,save=create_then_preview(flow,pos,preview,verify_before=still_empty)
        before_save=capture(root)
        pos_key=pos.relative_to(root).as_posix()
        mark=(pos/PROJECT_FILE).relative_to(root).as_posix()
        need(set(before_save)==set(before_create)|{mark} and all(
             before_save[k]==before_create[k] for k in before_create if k!=pos_key),
             "EXACT_ONE_CREATION_LEAF_BEFORE_SAVE")
        flow.send("CONFIRM SAVE "+save)
        finish=flow.finish()
        if finish.stderr.rstrip(b"\r\n")==GUIDED_UNKNOWN: hold_result(finish)
        need(finish.returncode==0 and not finish.stderr and
             finish.stdout==canonical({"status":"SAVED","project_id":identity})+b"\n",
             "EXACT_GUIDED_SAVE_RECEIPT")
    after_save=capture(root)
    draft=(pos/DRAFT_FILE).relative_to(root).as_posix()
    need(set(after_save)==set(before_save)|{draft} and all(
         after_save[k]==before_save[k] for k in before_save if k!=pos_key)
         and {p.name for p in pos.iterdir()}=={PROJECT_FILE,DRAFT_FILE}
         and source.read_bytes()==body,"EXACT_TWO_RESULT_LEAVES_NO_OTHER_WRITES")

    PHASE="EXISTING_VALID_DRAFT_IS_NOT_REPLACED"
    rejects(launcher,caller,monitored,*options(pos,source,pin))

    PHASE="OLD_PRODUCT_106_FRESH_READ_AFTER_SOURCE_GONE"
    source.rename(moved/source.name)
    need(not os.path.lexists(source),"ORIGINAL_REMOVED_AFTER_GUIDED_EXIT")
    before=capture(root)
    p=run_draft(launcher,fresh,*open_opts(pos,identity))
    opened=accepted(p)
    need(opened=={"status":"LOCAL_DRAFT_OPENED","project_id":identity,"scope":SCOPE,
                  "draft_sha256":sha(wire),"draft_size":len(wire),
                  "draft_capsule_b64":base64.b64encode(wire).decode("ascii"),"draft":native},
         "EXACT_EXISTING_106_REOPEN_UNSENT")
    need(capture(root)==before and capture(work)==before_install and not list(fresh.iterdir())
         and checkout_unavailable(a.checkout_probe),"PRODUCT_READ_AND_INSTALL_UNCHANGED")
    return {"status":"DF109_INSTALLED_GUIDED_FIRST_OFFLINE_DRAFT_PASS","ordinary":True,"source_free":True,
            "external_verify_before_run":True,"separate_live_create_save":True,"exact_native_w06_display":True,
            "no_intermediate_capsule_or_manual_capsule_pin":True,"fresh_exact_106_open_after_source_move":True,
            "refusals_zero_or_only_previous_confirmed_effect":True,"observed_eligible_writes_only":True,
            "formal_acceptance":False,"bundle_sha256":a.sha256,"installer_sha256":a.installer_sha256}


def exercise(a):
    global PHASE
    PHASE = "HOST_SCOPE"
    need(os.environ.get("GITHUB_ACTIONS") == "true" and
         os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted" and
         os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow" and
         os.environ.get("GITHUB_EVENT_NAME") == "push" and
         os.environ.get("GITHUB_REF") == "refs/heads/work/w06-guided-first-offline-draft-109" and
         os.environ.get("GITHUB_SHA") == a.candidate_commit, "HOST_SCOPE")
    need(all(re.fullmatch(r"[0-9a-f]{64}", x) for x in (a.sha256,a.installer_sha256)) and
         re.fullmatch(r"[0-9a-f]{40}", a.candidate_commit) and
         a.package_label == "distillflow-personal-cloud@0.87.0", "FIXED_INPUT")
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
    PHASE="LINUX_REFUSES_GUIDED_ENTRY"
    root=a.scratch/"empty-root"
    root.mkdir(mode=0o700)
    source=put(a.scratch/"synthetic-task.txt",TASKS[0])
    rejects(launcher,a.scratch,(a.scratch,),*options(root,source,sha(TASKS[0])))
    need(not list(root.iterdir()) and source.read_bytes()==TASKS[0]
         and checkout_unavailable(a.checkout_probe),"LINUX_NOT_MUTATED")
    return {"status":"DF109_LINUX_REFUSAL_PASS","ordinary":True,"source_free":True,
            "external_verify_before_run":True,"not_supported":"WINDOWS_ONLY","observed_workspace_unchanged":True,
            "bundle_sha256":a.sha256,"installer_sha256":a.installer_sha256}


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
        print(f"DF109_HOLD:{PHASE}:{detail}:{FAULT}:{code:d}",file=sys.stderr)
        return 2
    print(json.dumps(proof,sort_keys=True,separators=(",",":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
