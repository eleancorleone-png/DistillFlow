"""108 hosted witness: one explicitly approved local reviewed revision."""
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


def windows_exercise(a,launcher,work):
    global PHASE
    root=a.scratch/"revision-proof"
    root.mkdir()
    picked,caller,fresh,moved=(root/n for n in ("picked","caller","fresh","moved"))
    for p in (picked,caller,fresh,moved): p.mkdir()
    sid=current_windows_sid(root)
    a_root,b_root,broad=(root/n for n in ("personal-a","personal-b","unsafe"))
    for p in (a_root,b_root): private(p,sid)
    private(broad,sid,unsafe=True)
    managed=root/"managed-parent"
    managed.mkdir()
    (managed/".distillflow").mkdir()
    managed_root=managed/"otherwise-private"
    private(managed_root,sid)
    before_install=capture(work)

    PHASE="EXPLICIT_106_BASELINE_SHARED_CONTENT_DISTINCT_PROJECTS"
    base_src=put(picked/"old-source.txt",TASKS[0])
    revision=put(picked/"current-revision.txt",EDIT)
    pin=sha(revision.read_bytes())
    base_wire,base_packet=byte_oracle(launcher,caller,base_src,TASKS[0])
    new_wire,new_packet=byte_oracle(launcher,caller,revision,EDIT)
    need(base_wire!=new_wire,"REVISION_NOT_IDENTICAL")
    old_capsule=put(picked/"old-selected-capsule.json",base_wire)
    old_pin=sha(old_capsule.read_bytes())
    ia,ib=(created(launcher,caller,p) for p in (a_root,b_root))
    need(ia!=ib,"TWO_DIFFERENT_PROJECT_IDS")
    for folder,identity in ((a_root,ia),(b_root,ib)):
        got=accepted(run_draft(launcher,caller,*save_opts(folder,identity,old_capsule,old_pin)))
        need(got=={"status":"LOCAL_DRAFT_SAVED","project_id":identity,"scope":SCOPE,
                   "draft_sha256":old_pin},"106_EXACT_OLD_SAVE")
        check_open(launcher,caller,folder,identity,base_wire,base_packet,current="ORIGINAL",chosen="ORIGINAL")
    for p in (old_capsule,base_src): p.rename(moved/p.name)
    need(all(not os.path.lexists(p) for p in (old_capsule,base_src)), "OLD_EXTERNAL_PATHS_GONE")

    PHASE="107_SAME_REPORT_DISTINCT_PROJECT_CONTEXT"
    r1,d1=accepted_review(launcher,fresh,a_root,ia,revision,pin)
    r2,d2=accepted_review(launcher,fresh,b_root,ib,revision,pin)
    need(r1==r2 and d1==d2 and r1.endswith(b"\n") and not r1.endswith(b"\r\n")
         and d1["comparison"]["projected_content_changed"] is True,"SAME_107_RAW_REPORT_PIN")
    review_pin=sha(r1)
    normal=revise_args(V2,a_root,ia,revision,pin,review_pin)
    other=revise_args(V2,b_root,ib,revision,pin,review_pin)
    untouched=(root,work)
    ambig=put(picked/"clarify.txt",AMBIGUOUS)
    same=put(picked/"unchanged-selected.txt",TASKS[0])
    stale=put(picked/"stale.txt",EDIT+b"Suggestion: Keep sample 23.\n")

    PHASE="REJECTION_BEFORE_CONFIRM"
    for args in (
        revise_args(V2,a_root,ib,revision,pin,review_pin),
        revise_args(V2,broad,ia,revision,pin,review_pin),
        revise_args(V2,managed_root,ia,revision,pin,review_pin),
        revise_args(V2,a_root,ia,revision,"0"*64,review_pin),
        revise_args(V2,a_root,ia,revision,pin,"0"*64),
        revise_args(V2,a_root,ia,stale,pin,review_pin),
        revise_args(V2,a_root,ia,stale,sha(stale.read_bytes()),review_pin),
        revise_args(V2,a_root,ia,ambig,sha(ambig.read_bytes()),review_pin),
    ):
        hold(launcher,fresh,untouched,*args)
    same_wire,same_report=accepted_review(launcher,fresh,a_root,ia,same,sha(TASKS[0]))
    need(same_report["comparison"]["projected_content_changed"] is False,"UNCHANGED_107_CONTROL")
    hold(launcher,fresh,untouched,*revise_args(V2,a_root,ia,same,sha(TASKS[0]),sha(same_wire)))

    PHASE="EXPLICIT_DECLINE_CROSS_CONTEXT_AND_STALE_CHALLENGE"
    stable=capture(root)
    decline,_=retain_with_decision(launcher,fresh,normal,ia,pin,review_pin,lambda _: None)
    peer,_=retain_with_decision(launcher,fresh,other,ib,pin,review_pin,lambda _: decline)
    replay,_=retain_with_decision(launcher,fresh,normal,ia,pin,review_pin,lambda _: decline)
    need(len({decline,peer,replay})==3 and capture(root)==stable
         and not (a_root/REVISION_FILE).exists() and not (b_root/REVISION_FILE).exists(),
         "NO_GRANT_CROSS_PROJECT_OR_PROCESS")

    PHASE="LATE_MANAGED_PATH_REFUSED_AFTER_CONFIRM"
    local_input=picked/"newly-managed"
    local_input.mkdir()
    late=put(local_input/"still-identical-revised.txt",EDIT)
    late_options=revise_args(V2,a_root,ia,late,pin,review_pin)
    before_projects=[capture(p) for p in (a_root,b_root,work)]
    def late_marker(current):
        (local_input/".distillflow").mkdir()
        return current
    late_nonce,_=retain_with_decision(launcher,fresh,late_options,ia,pin,review_pin,late_marker)
    need(late_nonce not in {decline,peer,replay} and
         [capture(p) for p in (a_root,b_root,work)]==before_projects
         and late.read_bytes()==EDIT,"NO_WRITE_AFTER_SELECTED_PATH_BECOMES_MANAGED")

    PHASE="ONE_CURRENT_EXPLICIT_RETAIN"
    before=capture(root)
    challenge,saved=retain_with_decision(launcher,fresh,normal,ia,pin,review_pin,lambda token:token,
                                          accepted_save=True)
    need(challenge not in {decline,peer,replay,late_nonce} and
         saved=={"status":"LOCAL_DRAFT_REVISION_RETAINED","project_id":ia,"scope":SCOPE,
                 "draft_sha256":sha(new_wire),"revised_source_sha256":pin,"review_sha256":review_pin},
         "ONE_EXACT_RETAIN_RECEIPT")
    after=capture(root)
    folder=a_root.relative_to(root).as_posix()
    leaf=(a_root/REVISION_FILE).relative_to(root).as_posix()
    need(set(after)==set(before)|{leaf}
         and all(before[k]==after[k] for k in before if k!=folder)
         and {p.name for p in a_root.iterdir()}=={PROJECT_FILE,DRAFT_FILE,REVISION_FILE},
         "SINGLE_NEW_LEAF_ORIGINALS_UNCHANGED")

    PHASE="FRESH_OPEN_REVISED_AND_EXPLICIT_ORIGINAL"
    kept=capture(root)
    check_open(launcher,fresh,a_root,ia,new_wire,new_packet,current="REVISION",chosen="REVISION")
    check_open(launcher,fresh,a_root,ia,base_wire,base_packet,current="REVISION",chosen="ORIGINAL",explicit_original=True)
    check_open(launcher,fresh,b_root,ib,base_wire,base_packet,current="ORIGINAL",chosen="ORIGINAL")
    need(capture(root)==kept,"FRESH_READ_NO_WRITE")
    hold(launcher,fresh,untouched,*normal)

    PHASE="ISOLATED_COPIED_OCCUPIED_CORRUPT_AND_PENDING"
    copied=b_root/REVISION_FILE
    copied_wire=(a_root/REVISION_FILE).read_bytes()
    put(copied,copied_wire)
    hold(launcher,fresh,untouched,*other)
    hold(launcher,fresh,untouched,*open_v2(b_root,ib))
    hold(launcher,fresh,untouched,*open_v2(b_root,ib,True))
    need(copied_wire.startswith(b"{"),"CANONICAL_FOREIGN_REVISION")
    copied.write_bytes(b"["+copied_wire[1:])
    hold(launcher,fresh,untouched,*open_v2(b_root,ib))
    hold(launcher,fresh,untouched,*open_v2(b_root,ib,True))
    copied.unlink()
    put(b_root/(PENDING+"1"*32),b"synthetic known pending-state refusal only")
    hold(launcher,fresh,untouched,*open_v2(b_root,ib))
    hold(launcher,fresh,untouched,*other)
    need(capture(work)==before_install and revision.read_bytes()==EDIT and not list(fresh.iterdir())
         and all(not os.path.lexists(p) for p in (old_capsule,base_src))
         and checkout_unavailable(a.checkout_probe),"FINAL_SCOPE_UNCHANGED")
    return {"status":"DF108_INSTALLED_ONE_LOCAL_REVIEWED_REVISION_PASS","ordinary":True,"source_free":True,
            "external_verify_before_run":True,"distinct_projects_equal_107_pin":True,
            "foreign_and_stale_challenge_denied":True,"late_managed_path_denied":True,
            "one_current_confirmed_retain":True,
            "fresh_default_revision_and_explicit_original":True,"observed_eligible_writes_only":True,
            "occupied_corrupt_copied_pending_refused":True,"local_consistency_only":True,
            "formal_acceptance":False,"bundle_sha256":a.sha256,"installer_sha256":a.installer_sha256}


def exercise(a):
    global PHASE
    PHASE = "HOST_SCOPE"
    need(os.environ.get("GITHUB_ACTIONS") == "true" and
         os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted" and
         os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow" and
         os.environ.get("GITHUB_EVENT_NAME") == "push" and
         os.environ.get("GITHUB_REF") == "refs/heads/work/w06-one-local-reviewed-revision-108" and
         os.environ.get("GITHUB_SHA") == a.candidate_commit, "HOST_SCOPE")
    need(all(re.fullmatch(r"[0-9a-f]{64}", x) for x in (a.sha256,a.installer_sha256)) and
         re.fullmatch(r"[0-9a-f]{40}", a.candidate_commit) and
         a.package_label == "distillflow-personal-cloud@0.86.0", "FIXED_INPUT")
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
    PHASE="LINUX_REFUSED_BEFORE_CONFIRM_OR_WRITE"
    root=a.scratch/"not-supported-private-root"
    root.mkdir(mode=0o700)
    source=put(a.scratch/"synthetic-revision.txt",EDIT)
    identity="3c532e4f-abc2-40dc-a129-7fa2efe2b2eb"
    for args in (open_v2(root,identity),open_v2(root,identity,True),
                 revise_args(V2,root,identity,source,sha(EDIT),"1"*64)):
        hold(launcher,a.scratch,(a.scratch,),*args)
    need(not list(root.iterdir()) and source.read_bytes()==EDIT
         and checkout_unavailable(a.checkout_probe),"LINUX_NOT_MUTATED")
    return {"status":"DF108_LINUX_REFUSAL_PASS","ordinary":True,"source_free":True,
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
        print(f"DF108_HOLD:{PHASE}:{detail}:{FAULT}:{code:d}",file=sys.stderr)
        return 2
    print(json.dumps(proof,sort_keys=True,separators=(",",":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
