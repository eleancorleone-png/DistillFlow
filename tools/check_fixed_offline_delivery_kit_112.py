"""112 hosted witness: kit-only ordinary consumer follows pinned guide."""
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


VERIFY_CURRENT="current-offline-draft-verify"
VERIFY_HOLD=b"CURRENT_OFFLINE_DRAFT_VERIFY_HOLD"
ROLES=("baseline","proposal","policy")
MATERIAL_SOURCE=b"def tally(n):\r\n    return n + 7\r\n"
GUIDE_TASK=b"Goal: Count synthetic lighthouse cards.\r\nRequirement: Keep the west stack.\r\nInference: Green label is a clue.\r\n"


def exact_proc(p,code):
    need(p.returncode==code and not p.stderr,"EXACT_EXIT_EXPECTED")
    return row(p.stdout)


def role_args(material,pins,include_paths=False):
    return [x for role in ROLES for x in (
        ["--"+role,str(material[role]),"--"+role+"-sha256",pins[role]]
        if include_paths else ["--"+role+"-sha256",pins[role]])]


def new_args(mode,root,identity):
    return [VERIFY_CURRENT,mode,"--directory",str(root),"--project-id",identity]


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


PRODUCT_COMMIT="8d0f3a6eb33a83409773f3266664c0872d5a7e2d"
PRODUCT_LABEL="distillflow-personal-cloud@0.89.0"
INNER_PIN="37dcd5c043e1a1203ab12f0143ff02dfd42e9e5e387f665ecc1e2bb0ca0db455"
INSTALLER_PIN="6233f43079b21cabab3c4b70ca3216252776df4848cfea5ac1b263fa2daec3ba"
LIMITS={"INSTALL.md":65536,"bundle_installer.py":262144,"distillflow-product.zip":33554432,
        "kit-manifest.json":65536}
GUIDE_MAP=(
    "verify $Product --sha256 $InnerPin",
    "init-workspace $Workspace",
    "install $Product --sha256 $InnerPin --workspace $Workspace",
    "verify-installed $Product --sha256 $InnerPin --workspace $Workspace",
    "$Launch doctor",
    "guided-first-offline-draft --directory",
    "current-offline-draft-verify --binding-preview --directory",
    "local-verify-result retain --directory",
    "local-verify-result open --directory",
)
TASK=b"Goal: Count public conservatory cards.\r\nRequirement: Keep blue labels in arrival order.\r\nInference: Treat the west shelf as a clue.\r\n"


def diagnostic_attempt(expected, operation):
    try:
        operation()
    except Hold as exc:
        need(str(exc)==expected,"EXACT_PREEXEC_REFUSAL")
    else:
        raise Hold("PREEXEC_MUST_REFUSE")


def unpack(kit,outer,inner,installer,destination,*,expected_kit_source_commit):
    need(type(expected_kit_source_commit) is str
         and re.fullmatch(r"[0-9a-f]{40}",expected_kit_source_commit),"EXPECTED_KIT_SOURCE_COMMIT")
    from io import BytesIO
    need(0<plain(kit).st_size<=34*1024*1024,"OUTER_BOUND")
    with kit.open("rb") as f:
        raw=f.read(34*1024*1024+1)
    need(0<len(raw)<=34*1024*1024 and sha(raw)==outer,"EXTERNAL_OUTER_PIN")
    with zipfile.ZipFile(BytesIO(raw)) as z:
        infos=z.infolist()
        need(len(infos)==4 and {i.filename for i in infos}==set(LIMITS),"EXACT_FOUR_ROOT_MEMBERS")
        for entry in infos:
            need(not entry.is_dir() and entry.create_system==3
                 and stat.S_ISREG(entry.external_attr>>16) and entry.compress_type==zipfile.ZIP_STORED
                 and 0<entry.file_size<=LIMITS[entry.filename] and not entry.flag_bits&1,
                 "PLAIN_ROOT_KIT_MEMBER")
        payload={name:z.read(name) for name in LIMITS}
        need(all(len(payload[i.filename])==i.file_size for i in infos),"CHECK_MEMBERS_BOUND")
    need(sha(payload["distillflow-product.zip"])==inner,"EXTERNAL_INNER_PIN")
    need(sha(payload["bundle_installer.py"])==installer,"EXTERNAL_INSTALLER_PIN")
    info=row(payload["kit-manifest.json"])
    need(info["candidate_commit"]==PRODUCT_COMMIT and info["kit_source_commit"]==expected_kit_source_commit
         and info["package_label"]==PRODUCT_LABEL and info["inner_sha256"]==inner and
         info["members"]=={name:{"bytes":len(body),"sha256":sha(body)} for name,body in payload.items()
                           if name!="kit-manifest.json"},"MANIFEST_INFORMATION_MATCH")
    guide=payload["INSTALL.md"].decode("utf-8")
    need(all(token in guide for token in GUIDE_MAP) and PRODUCT_COMMIT in guide,"DOC_COMMAND_SEQUENCE")
    destination.mkdir(mode=0o700)
    for name,body in payload.items(): put(destination/name,body)
    return {"outer_bytes":len(raw),"kit_members":len(infos),"guide_sha256":sha(payload["INSTALL.md"])}


def independent_expectation(bundle,pin):
    with zipfile.ZipFile(bundle) as z:
        manifest=row(z.read(MANIFEST))
        files=set(manifest["files"])
        need(INERT in files and set(z.namelist())==files|{MANIFEST}
             and row(z.read(INERT))["candidate_commit"]==PRODUCT_COMMIT,"PINNED_INNER_PROVENANCE")
    dirs={p.as_posix() for name in files for p in PurePosixPath(name).parents if p!=PurePosixPath(".")}
    return {"status":"INSTALLED_TREE_MATCH","scope":"PINNED_PACKAGE_TREE_AT_CHECK_TIME",
            "sha256":pin,"workspace_relative_path":PRODUCT_LABEL,"file_count":len(files)+1,
            "directory_count":len(dirs)}



# 113 is only an observation of the existing installed entrypoint, never a
# product input, an authorization, or a general-purpose task format.
CONTINUE_113 = r'''
import json,sys
p=json.load(sys.stdin)
if (set(p)!={"project_id","current","draft_sha256","binding_sha256","request","verdict","origin","facts"}
    or p["request"]!="UNSENT" or p["origin"]!="UNVERIFIED"):
    raise SystemExit(2)
roles={}
for role,text in p["facts"]:
    if role in roles or not isinstance(text,str) or not text:
        raise SystemExit(2)
    roles[role]=text
if set(roles)!={"goal","confirmed","inferred"}:
    raise SystemExit(2)
if p["verdict"]=="LOCAL_CANDIDATE_MATCHED":
    next_action="REQUEST_TASK_RESULT_EVIDENCE"
elif p["verdict"]=="LOCAL_CANDIDATE_MISMATCH":
    next_action="REVIEW_LOCAL_MISMATCH"
else:
    raise SystemExit(2)
print(json.dumps({"next_action":next_action,"goal":roles["goal"],
                  "requirement":roles["confirmed"],"completion":"NOT_ESTABLISHED"}))
'''


def continuation_113(opened, identity, pin, caller):
    from base64 import b64decode
    draft, verdict = opened["draft"], opened["result"]
    need(opened["project_id"] == verdict["project_id"] == identity
         and opened["current"] == opened["selected"] == verdict["current"]
         and verdict["binding_sha256"] == pin,"CONTINUATION_BINDING")
    w06 = row(b64decode(draft["instruction_request"]["original_b64"], validate=True))
    records = w06["records"]
    need(type(records) is list and len(records) == 3
         and all(type(x["text"]) is str and 0 < len(x["text"]) < 160 for x in records),
         "CONTINUATION_FACTS")
    projection = canonical(dict(project_id=opened["project_id"], current=opened["current"],
        draft_sha256=sha(canonical(draft)), binding_sha256=verdict["binding_sha256"],
        request=draft["status"], verdict=verdict["status"], origin=verdict["origin"],
        facts=[[x["role"],x["text"]] for x in records]))
    # No source selection, paths, prior history or oracle are passed to the
    # pure subprocess. The subprocess is not a distinct OS security principal.
    proc = subprocess.run([sys.executable,"-I","-B","-S","-c",CONTINUE_113],
        input=projection,capture_output=True,cwd=caller,timeout=15)
    answer = exact_proc(proc,0)
    need(answer == {"next_action":"REQUEST_TASK_RESULT_EVIDENCE",
         "goal":"Count public lighthouse lenses.","requirement":"Keep amber lenses in arrival order.",
         "completion":"NOT_ESTABLISHED"},"CONTINUATION_EXTERNAL_ORACLE")
    return {"continuation_projection_sha256":sha(projection),
            "continuation_fresh_deterministic_consumer":True,
            "continuation_derived_unperformed_step":True,
            "continuation_wrong_binding_refused":True,
            "continuation_actual_model_consumption":False}

GOAL_116 = "Check that a ticket tally preserves blue-label arrival order, not just count."
REQ_116 = "Preserve the arrival order of blue labels and exclude red labels."
BRANCH_116 = "refs/heads/work/w09-one-synthetic-model-handoff-116"
CHANNEL_116 = "ONE_PUBLIC_SYNTHETIC_OUTPUT"
KIT_TOOLING_116 = "c8ec97fb3548548e64733e0c0ef78e18a1836ae1"
LEGACY_WITNESS_BRANCHES = (
    "refs/heads/work/w14-fixed-offline-delivery-kit-112",
    "refs/heads/work/w09-model-first-local-continuation-witness-113",
)


def expected_kit_source(environment, *, windows):
    """Resolve the exact transport provenance, separately from witness HEAD."""
    execution = environment.get("GITHUB_SHA","")
    branch = environment.get("GITHUB_REF","")
    channel = environment.get("DF116_APPROVED_CHANNEL","")
    need(type(execution) is str and re.fullmatch(r"[0-9a-f]{40}",execution),"HOST_SOURCE_SHA")
    if branch == BRANCH_116:
        need(windows and channel==CHANNEL_116,"APPROVED_116_CHANNEL_SCOPE")
        return KIT_TOOLING_116
    need(branch in LEGACY_WITNESS_BRANCHES and not channel,"APPROVED_116_CHANNEL_SCOPE")
    return execution


def windows_flow(launcher,scratch,clean,candidate_version):
    global PHASE
    import base64
    area=scratch/"bounded-consumption"
    area.mkdir()
    caller=area/"caller"
    caller.mkdir()
    private_root=area/"chosen-private"
    private(private_root,current_windows_sid(area))
    material_dir=area/"public-selections"
    material_dir.mkdir()
    continuation = os.environ.get("GITHUB_REF") == "refs/heads/work/w09-model-first-local-continuation-witness-113"
    selected_task = (b"Goal: Count public lighthouse lenses.\r\n"
                     b"Requirement: Keep amber lenses in arrival order.\r\n"
                     b"Inference: Treat a north dial as a clue.\r\n") if continuation else TASK
    handoff = os.environ.get("GITHUB_REF") == BRANCH_116
    if handoff:
        selected_task=("Goal: "+GOAL_116+"\r\nRequirement: "+REQ_116+"\r\n").encode("ascii")
    source=put(material_dir/"selected-task.txt",selected_task)
    mode=options(private_root,source,sha(selected_task))
    PHASE="GUIDE_109_SEPARATE_CREATE_AND_SAVE"
    with Guided(launcher,caller,mode) as flow:
        identity,create=prompt(flow.read(),"CONFIRM_CREATE")
        need(not list(private_root.iterdir()),"CREATE_NOT_PREWRITTEN")
        flow.send("CONFIRM CREATE "+create)
        shown=flow.read()
        need(set(shown)=={"status","w06"} and shown["status"]=="UNSENT_PREVIEW"
             and shown["w06"]["source_sha256"]==sha(selected_task)
             and [(item["role"],item["text"]) for item in shown["w06"]["records"]]==
                 ([("goal",GOAL_116),("confirmed",REQ_116)] if handoff else
                  [("goal","Count public lighthouse lenses."),
                   ("confirmed","Keep amber lenses in arrival order."),
                   ("inferred","Treat a north dial as a clue.")] if continuation else
                  [("goal","Count public conservatory cards."),
                   ("confirmed","Keep blue labels in arrival order."),
                   ("inferred","Treat the west shelf as a clue.")]),"ACTUAL_SELECTED_W06_ROLES")
        _,save=prompt(flow.read(),"CONFIRM_SAVE",identity)
        need(create!=save and {p.name for p in private_root.iterdir()}=={PROJECT_FILE},
             "ACTUAL_SEPARATE_CONFIRM_AND_NO_CAPSULE_FILE")
        flow.send("CONFIRM SAVE "+save)
        proc=flow.finish()
        if proc.stderr.rstrip(b"\r\n")==GUIDED_UNKNOWN: hold_result(proc)
        need(exact_proc(proc,0)=={"status":"SAVED","project_id":identity},"GUIDE_109_ACTUAL_SAVE")

    PHASE="GUIDE_110_HASH_ONLY_BINDING_PREVIEW"
    policy={"schema":"DF-INTEGER-REVIEW/1","target":"tally","signature":["n"],
            "cases":[{"inputs":[3],"expected":5},{"inputs":[-4],"expected":-2}]}
    materials=dict(zip(ROLES,(put(material_dir/"integer-data.txt",MATERIAL_SOURCE),
                              put(material_dir/"proposal.json",canonical({"before":"n + 7","after":"n + 2"})+b"\n"),
                              put(material_dir/"policy.json",canonical(policy)+b"\n"))))
    pins={r:sha(p.read_bytes()) for r,p in materials.items()}
    before=capture(area)
    binding=exact_proc(launch(launcher,*new_args("--binding-preview",private_root,identity),
                              *role_args(materials,pins),cwd=caller),0)
    pin=binding.get("binding_sha256")
    need(re.fullmatch(r"[0-9a-f]{64}",pin or "") and binding.get("status")=="LOCAL_BINDING_PREVIEW"
         and binding.get("current")=="ORIGINAL" and binding.get("project_id")==identity
         and capture(area)==before,"GUIDE_110_READ_ONLY_CURRENT_PREVIEW")

    PHASE="GUIDE_111_ONE_REAL_EVALUATE_AND_KEEP"
    with Guided(launcher,caller,keep_options(private_root,identity,pin,materials,pins)) as flow:
        result=flow.read()
        need(result=={"status":"LOCAL_CANDIDATE_MATCHED","schema":"DF-LOCAL-OFFLINE-DRAFT-DATA-RESULT/1",
                      "scope":SCOPE,"origin":"UNVERIFIED","binding_sha256":pin,"project_id":identity,
                      "current":"ORIGINAL","comparison":{"cases":case_rows(-2),
                          "baseline_totals":{"matched":0,"mismatch":2},
                          "candidate_totals":{"matched":2,"mismatch":0}},**dict.fromkeys(SAFETY,False)},
             "GUIDE_111_ACTUAL_DATA_RESULT")
        consent=flow.read()
        code=consent.get("challenge")
        need(re.fullmatch(r"[0-9a-f]{64}",code or "") and
             consent=={"status":"CONFIRM_KEEP_LOCAL_VERIFY_RESULT","project_id":identity,"challenge":code}
             and capture(area)==before,"GUIDE_111_EXPLICIT_KEEP_AFTER_RESULT")
        flow.send("CONFIRM KEEP "+code)
        proc=flow.finish()
        if proc.stderr.rstrip(b"\r\n")==KEEP_UNKNOWN: keep_hold(proc)
        need(exact_proc(proc,0)=={"status":"LOCAL_VERIFY_RESULT_KEPT","project_id":identity},
             "GUIDE_111_KEEP_SUCCESS")
    after=capture(area)
    want=(private_root/KEEP_LEAF).relative_to(area).as_posix()
    dirkey=private_root.relative_to(area).as_posix()
    need(set(after)==set(before)|{want} and all(before[k]==after[k] for k in before if k!=dirkey)
         and {p.name for p in private_root.iterdir()}=={PROJECT_FILE,DRAFT_FILE,KEEP_LEAF},
         "EXACT_ONLY_GUIDE_PRODUCT_LEAVES")

    PHASE="GUIDE_111_FRESH_OPEN_AFTER_EXTERNALS_MOVED"
    moved=area/"unselected-moved"
    moved.mkdir()
    all_roles=(source,*materials.values())
    for path in all_roles: path.rename(moved/path.name)
    need(all(not os.path.lexists(p) for p in all_roles),"EXTERNAL_MATERIALS_ABSENT")
    after=capture(area)
    opened=exact_proc(launch(launcher,*open_keep(private_root,identity),cwd=caller),0)
    draft=opened["draft"]
    need(set(opened)=={"status","project_id","current","selected","draft","result"}
         and opened["status"]=="LOCAL_VERIFY_RESULT_OPENED" and opened["project_id"]==identity
         and opened["current"]==opened["selected"]=="ORIGINAL" and opened["result"]==result
         and draft.get("status")=="UNSENT" and draft.get("selected_sha256")==sha(selected_task)
         and row(base64.b64decode(draft["instruction_request"]["original_b64"],validate=True))==shown["w06"]
         and capture(area)==after and capture(clean)==WINDOWS_INSTALL_BEFORE and not list(caller.iterdir()),
         "EXACT_SAVED_RESULT_AND_SHOWN_DRAFT_UNCHANGED")
    verified = {"actual_guide_109_and_111":True,"actual_evaluations_requested":1,
                "fresh_result_after_inputs_removed":True,"observed_exact_product_leaves":True}
    if continuation:
        PHASE="CONTINUATION_TEST_OBSERVATION"
        wrong = "10000000-0000-4000-8000-000000000001"
        need(wrong != identity,"DISTINCT_FIXTURE_BINDING")
        keep_hold(launch(launcher,*open_keep(private_root,wrong),cwd=caller))
        verified.update(continuation_113(opened,identity,pin,caller))
        need(capture(area)==after and capture(clean)==WINDOWS_INSTALL_BEFORE and
             not list(caller.iterdir()),"CONTINUATION_NO_WRITE_OBSERVED")
    if handoff:
        PHASE="APPROVED_116_MINIMAL_PROJECTION"
        records=row(base64.b64decode(draft["instruction_request"]["original_b64"],validate=True))["records"]
        result=opened["result"]
        need([(x["role"],x["text"]) for x in records]==[("goal",GOAL_116),("confirmed",REQ_116)]
             and result["status"]=="LOCAL_CANDIDATE_MATCHED" and result["origin"]=="UNVERIFIED"
             and result["binding_sha256"]==pin and candidate_version=="0.89.0",
             "APPROVED_116_EXACT_SYNTHETIC_SCOPE")
        verified["approved_handoff_116"]=dict(goal=records[0]["text"],constraints=[records[1]["text"]],
            candidate_version=candidate_version,local_verdict=result["status"])
    return verified


def exercise(a):
    import time
    from types import SimpleNamespace
    global PHASE,WINDOWS_INSTALL_BEFORE
    started=time.monotonic()
    PHASE="SOURCE_FREE_CONSUMER_SCOPE"
    need(os.environ.get("GITHUB_ACTIONS")=="true" and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted"
         and os.environ.get("GITHUB_REPOSITORY")=="eleancorleone-png/DistillFlow"
         and os.environ.get("GITHUB_EVENT_NAME")=="push" and
         os.environ.get("GITHUB_REF") in ("refs/heads/work/w14-fixed-offline-delivery-kit-112",
                                           "refs/heads/work/w09-model-first-local-continuation-witness-113",BRANCH_116)
         and re.fullmatch(r"[0-9a-f]{40}",os.environ.get("GITHUB_SHA","")),"HOST_SCOPE")
    handoff=os.environ.get("GITHUB_REF")==BRANCH_116
    expected_source=expected_kit_source(os.environ,windows=os.name=="nt")
    need(a.kit.is_absolute() and a.scratch.is_absolute() and a.checkout_probe.is_absolute()
         and checkout_unavailable(a.checkout_probe),"SOURCE_REACHABLE")
    need(a.inner_sha256==INNER_PIN and a.installer_sha256==INSTALLER_PIN
         and re.fullmatch(r"[0-9a-f]{64}",a.outer_sha256),"EXTERNAL_PINS_SCOPE")
    plain(a.scratch,directory=True)
    if os.name=="nt":
        need(ctypes.windll.shell32.IsUserAnAdmin()==0,"ORDINARY_CONSUMER")
    else:
        st=a.scratch.lstat()
        need(sys.platform=="linux" and os.geteuid()!=0 and st.st_uid==os.geteuid()
             and stat.S_IMODE(st.st_mode)==0o700,"PRIVATE_NONROOT_CONSUMER")
    need(set(p.name for p in a.kit.parent.iterdir()).isdisjoint({"bundle_installer.py","distillflow-product.zip"}),
         "NO_SEPARATE_TRANSPORT_PAYLOAD")

    PHASE="OUTER_AND_INNER_PIN_BEFORE_STAGING_OR_TARGET"
    def flip(s):
        return ("1" if s[0]=="0" else "0")+s[1:]
    stage=a.scratch/"verified-stage"
    if not handoff:
        for failure,outer,inner in (("EXTERNAL_OUTER_PIN",flip(a.outer_sha256),a.inner_sha256),
                                    ("EXTERNAL_INNER_PIN",a.outer_sha256,flip(a.inner_sha256))):
            diagnostic_attempt(failure,lambda:unpack(a.kit,outer,inner,a.installer_sha256,stage,
                                                     expected_kit_source_commit=expected_source))
            need(not os.path.lexists(stage),"REFUSED_KIT_CREATED_NO_STAGING")
    result=unpack(a.kit,a.outer_sha256,a.inner_sha256,a.installer_sha256,stage,
                  expected_kit_source_commit=expected_source)
    installer=stage/"bundle_installer.py"
    bundle=stage/"distillflow-product.zip"
    ns=SimpleNamespace(installer=installer,bundle=bundle,sha256=INNER_PIN,scratch=a.scratch,package_label=PRODUCT_LABEL)
    equal=independent_expectation(bundle,INNER_PIN)

    PHASE="GUIDE_VERIFY_AND_103_FIRST_EXTERIOR_CHECK"
    proof=exact_proc(launch(installer,"verify",bundle,"--sha256",INNER_PIN,cwd=a.scratch),0)
    need(proof.get("status")=="VERIFIED_NOT_INSTALLED" and
         proof["package"]["id"]+"@"+proof["package"]["version"]==PRODUCT_LABEL,"GUIDE_ACTUAL_VERIFY")
    clean,target=create_workspace(a.scratch,"install",ns)
    verify(ns,clean,success=equal)
    if not handoff:
        bad_work,bad_target=create_workspace(a.scratch,"disposable-neg",ns)
        old=(bad_target/INERT).read_bytes()
        need(old.startswith(b"{"),"INERT_DAMAGE_FIXTURE")
        (bad_target/INERT).write_bytes(b"["+old[1:])
        verify(ns,bad_work,expected_reasons=("VERIFY_INSTALLED_CONTENT",))
    before=capture(clean)
    launcher=target/"preview"/"launch.py"

    PHASE="GUIDE_FIRST_INSTALLED_DOCTOR"
    doc=exact_proc(launch(launcher,"doctor",cwd=a.scratch),0)
    need(doc=={"status":"INSTALLED_SOURCE_CONSISTENT","scope":"INSTALLED_SOURCE_RECORD_ONLY"},"GUIDE_ACTUAL_DOCTOR")
    if os.name=="nt":
        WINDOWS_INSTALL_BEFORE=before
        payload=windows_flow(launcher,a.scratch,clean,proof["package"]["version"])
        status="DF112_FIXED_OFFLINE_KIT_WINDOWS_PASS"
    else:
        PHASE="LINUX_SAFE_WINDOWS_ONLY_REFUSAL"
        ordinary=a.scratch/"private-test"
        ordinary.mkdir(mode=0o700)
        task=put(a.scratch/"public-test.txt",TASK)
        rejects(launcher,a.scratch,(a.scratch,),*options(ordinary,task,sha(TASK)))
        payload={"windows_guided_refusal":True,"windows_flow_run":False}
        status="DF112_FIXED_OFFLINE_KIT_LINUX_PASS"
    PHASE="FINAL_TRANSPORT_AND_INSTALL_CONSISTENCY"
    need(capture(clean)==before and checkout_unavailable(a.checkout_probe)
         and sha(a.kit.read_bytes())==a.outer_sha256,"CONSUMER_FINAL_CHAIN")
    return {**result,**payload,"status":status,"scope":"HOSTED_SYNTHETIC_NOT_DISTRIBUTED",
            "source_free":True,"ordinary":True,"external_verify_before_run":True,
            "wrong_outer_and_inner_pins_denied":not handoff,"damaged_tree_denied_before_product_code":not handoff,
            "actual_guide_install_commands":True,"outer_sha256":a.outer_sha256,
            "inner_sha256":INNER_PIN,"installer_sha256":INSTALLER_PIN,
            "consumer_seconds":round(time.monotonic()-started,3),"formal_acceptance":False}


def main():
    p=argparse.ArgumentParser(allow_abbrev=False)
    for name in ("kit","scratch","checkout-probe"): p.add_argument("--"+name,required=True,type=Path)
    for name in ("outer-sha256","inner-sha256","installer-sha256"): p.add_argument("--"+name,required=True)
    a=p.parse_args()
    try:
        proof=exercise(a)
    except (Hold,OSError,ValueError,KeyError,TypeError,RuntimeError,subprocess.SubprocessError,zipfile.BadZipFile) as e:
        label=str(e) if isinstance(e,Hold) else type(e).__name__
        code=getattr(e,"winerror",None) or getattr(e,"errno",None) or 0
        print(f"DF112_HOLD:{PHASE}:{label}:{FAULT}:{code:d}",file=sys.stderr)
        return 2
    print(json.dumps(proof,sort_keys=True,separators=(",",":")))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
