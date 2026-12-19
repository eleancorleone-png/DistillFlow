"""107 hosted witness: independent older oracle and installed local-only revision review."""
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


REVIEW="local-draft-revision-review"
REVIEW_HOLD=b"LOCAL_DRAFT_INTENT_REVIEW_HOLD"
ORACLE_PIN="da2bb9faec774afa60ff74877bc315c2f72d1eecb27e0208b00dd35d21fea52a"
ORACLE_COMMIT="b9e4a91ab3e69c4752c3de26b419f810738b4eef"
ORACLE_LABEL="distillflow-personal-cloud@0.84.0"
COMPARE=("source_bytes_changed","projected_content_changed","requirements","literals")
ADOPT_HOLD=dict.fromkeys(SAFETY,False)|{"status":"HOLD","reason":"TASK_INTENT_REVIEW_UNAVAILABLE"}


def review_args(root,identity,revised,pin):
    return (REVIEW,"--directory",str(root),"--project-id",identity,
            "--revised-source",str(revised),"--revised-source-sha256",pin)


def review_hold(launcher,cwd,*args):
    p=launch(launcher,*args,cwd=cwd)
    need(p.returncode==2 and p.stdout==b"" and
         p.stderr in (REVIEW_HOLD+b"\n",REVIEW_HOLD+b"\r\n"),"REVIEW_STRICT_HOLD")


def put(path,data):
    with path.open("xb") as f:
        need(f.write(data)==len(data),"FIXTURE_WRITE")
    return path


def selected(path,flag):
    return [flag,str(path),flag+"-sha256",sha(path.read_bytes())]


def install_oracle(a):
    from types import SimpleNamespace
    need(a.oracle_bundle is not None and a.oracle_bundle.is_absolute()
         and plain(a.oracle_bundle).st_size <= BOUND and sha(a.oracle_bundle.read_bytes())==ORACLE_PIN,
         "FIXED_HISTORICAL_ORACLE")
    older=SimpleNamespace(installer=a.installer,bundle=a.oracle_bundle,
                         sha256=ORACLE_PIN,package_label=ORACLE_LABEL,scratch=a.scratch)
    work,target=create_workspace(a.scratch,"historical-057",older)
    with zipfile.ZipFile(a.oracle_bundle) as z:
        manifest=row(z.read(MANIFEST))
        need(row(z.read(INERT))["candidate_commit"]==ORACLE_COMMIT,"ORACLE_PROVENANCE")
    dirs={parent.as_posix() for p in manifest["files"] for parent in PurePosixPath(p).parents
          if parent != PurePosixPath(".")}
    verify(older,work,success={"status":"INSTALLED_TREE_MATCH","scope":"PINNED_PACKAGE_TREE_AT_CHECK_TIME",
         "sha256":ORACLE_PIN,"workspace_relative_path":ORACLE_LABEL,
         "file_count":len(manifest["files"])+1,"directory_count":len(dirs)})
    return work,target/"preview"/"launch.py"


def windows_exercise(a,launcher,work):
    global PHASE
    PHASE="INDEPENDENT_057_EXTERNAL_INSTALL"
    old_work,old_launcher=install_oracle(a)
    snapshots=[capture(p) for p in (work,old_work)]
    root=a.scratch/"revision-proof"
    root.mkdir()
    inputs,moved,caller,after,adopt=(root/n for n in ("picked","moved","caller","after","adopt-control"))
    for p in (inputs,moved,caller,after,adopt): p.mkdir()
    fixtures=(
        (b"Goal: Sort bay cards.\r\nRequirement: Keep log /public/bay at 19 ms.\r\nInference: Review blue tray.\r\n",
         b"Goal: Sort harbor cards.\nRequirement: Keep log /public/harbor at 27 ms.\nInference: Review blue tray.\n"),
        (b"Goal: Count outdoor labels.\r\nRequirement: Retain 11 labels from /public/lot.\r\nInference: Check amber.\r\n",
         b"Goal: Count outdoor labels.\r\nRequirement: Retain 11 labels from /public/lot.\r\nInference: Check amber.\r\n"),
    )
    sid=current_windows_sid(root)
    folders=(root/"project-a",root/"project-b")
    unsafe=root/"unsafe"
    for p in folders: private(p,sid)
    private(unsafe,sid,unsafe=True)
    ids=tuple(created(launcher,caller,p) for p in folders)
    need(ids[0]!=ids[1],"DISTINCT_PROJECTS")
    jobs=[]
    for i,(before,revision) in enumerate(fixtures):
        PHASE="INDEPENDENT_057_BEFORE_MOVE"
        source=put(inputs/("original-"+str(i)+".txt"),before)
        revised=put(inputs/("revised-"+str(i)+".txt"),revision)
        ans=launch(old_launcher,"task-intent-prepare","--file",source,"--sha256",sha(before),cwd=caller)
        old_packet=accepted(ans)
        packet=put(inputs/("packet-"+str(i)+".json"),ans.stdout)
        oracle=accepted(launch(old_launcher,"task-intent-review",*selected(packet,"--baseline-packet"),
                  *selected(source,"--baseline-source"),*selected(revised,"--revised-source"),cwd=caller))
        need(oracle["status"]=="INTENT_CHANGE_REVIEW" and all(oracle.get(k) is False for k in SAFETY),
             "EXTERNAL_ORACLE_WIRE")
        comparisons={k:oracle[k] for k in COMPARE}
        if "goal_change" in oracle: comparisons["goal_change"]=oracle["goal_change"]
        if i==0:
            need(comparisons["source_bytes_changed"] and comparisons["projected_content_changed"]
                 and {"added","removed"} <= {x["change"] for x in comparisons["requirements"]}
                 and {"added","removed"} <= {x["change"] for x in comparisons["literals"]}
                 and "goal_change" in comparisons,"INDEPENDENT_CHANGED_GOAL_REQUIREMENT_LITERAL")
        else:
            need(comparisons["source_bytes_changed"] is False and comparisons["projected_content_changed"] is False
                 and "goal_change" not in comparisons and all(x["change"]=="retained"
                     for x in comparisons["requirements"]+comparisons["literals"]),"INDEPENDENT_NO_CHANGE")
        PHASE="EXPLICIT_106_BASELINE_STORE"
        wire,native=byte_oracle(launcher,caller,source,before)
        need(native==old_packet,"NATIVE_PREPARATION_PARITY")
        capsule=put(inputs/("baseline-"+str(i)+".json"),wire)
        pin=sha(capsule.read_bytes())
        saved=accepted(run_draft(launcher,caller,*save_opts(folders[i],ids[i],capsule,pin)))
        need(saved=={"status":"LOCAL_DRAFT_SAVED","project_id":ids[i],"scope":SCOPE,
                     "draft_sha256":pin},"EXACT_106_SAVE")
        jobs.append((source,packet,capsule,revised,wire,comparisons))
    PHASE="ORIGINAL_CAPSULE_AND_EXTERNAL_PACKET_REMOVED"
    for i,(source,packet,capsule,*_) in enumerate(jobs):
        for j,p in enumerate((source,packet,capsule)):
            p.rename(moved/("removed-"+str(i)+"-"+str(j)+".bin"))
    need(all(not os.path.lexists(p) for j in jobs for p in j[:3]),"PREVIOUS_SELECTIONS_ABSENT")

    PHASE="FRESH_LOCAL_REVIEW_AND_REFUSALS"
    ambiguous=put(inputs/"incomplete.txt",b"Goal: Compare public labels.\nConflict: Which public labels?\n")
    marked=root/"managed-revision"
    marked.mkdir()
    (marked/".distillflow").mkdir()
    guarded=put(marked/"valid-synthetic.txt",fixtures[0][1])
    store_before=capture(root)
    outputs=[]
    for i,(_,_,_,revision,_,expect) in enumerate(jobs):
        result=launch(launcher,*review_args(folders[i],ids[i],revision,sha(fixtures[i][1])),cwd=after)
        got=accepted(result)
        inputs_match={"baseline_source_sha256":sha(fixtures[i][0]),"revised_source_sha256":sha(fixtures[i][1])}
        expected={"status":"LOCAL_DRAFT_INTENT_REVIEW","scope":SCOPE,"origin":"UNVERIFIED",
                  "inputs":inputs_match,"comparison":expect,**dict.fromkeys(SAFETY,False)}
        need(got==expected,"LOCAL_COMPARISON_MATCHES_INDEPENDENT_057")
        outputs.append(result.stdout)
    rev=jobs[0][3]
    review_hold(launcher,after,*review_args(folders[0],ids[1],rev,sha(fixtures[0][1])))
    review_hold(launcher,after,*review_args(folders[0],ids[0],rev,"0"*64))
    review_hold(launcher,after,*review_args(folders[0],ids[0],guarded,sha(guarded.read_bytes())))
    review_hold(launcher,after,*review_args(unsafe,ids[0],rev,sha(fixtures[0][1])))
    q=launch(launcher,*review_args(folders[0],ids[0],ambiguous,sha(ambiguous.read_bytes())),cwd=after)
    need(q.returncode==2 and not q.stderr,"CLARIFY_EXIT")
    qdoc=row(q.stdout)
    need(set(qdoc)==set(SAFETY)|{"status","scope","origin","inputs","reason","clarification_ranges"}
         and qdoc["status"]=="LOCAL_DRAFT_INTENT_CLARIFY" and qdoc["scope"]==SCOPE
         and qdoc["origin"]=="UNVERIFIED" and all(qdoc[k] is False for k in SAFETY)
         and qdoc["inputs"]=={"baseline_source_sha256":sha(fixtures[0][0]),
                             "revised_source_sha256":sha(ambiguous.read_bytes())}
         and isinstance(qdoc["clarification_ranges"],list),"NONADOPTABLE_CLARIFY")
    need(capture(root)==store_before and not list(after.iterdir()),"LOCAL_REVIEW_NEVER_MUTATED")

    PHASE="VALID_063_CONTROL_REJECTS_LOCAL_RESULT_PIN"
    # Separate, explicitly selected legitimate 063 input (not the removed selection paths).
    adopt_capsule=put(adopt/"control-capsule.json",jobs[0][4])
    args=[*selected(adopt_capsule,"--draft-capsule"),*selected(rev,"--revised-source")]
    external=launch(launcher,"task-intent-review",*args,cwd=after)
    need(accepted(external).get("status")=="INTENT_CHANGE_REVIEW","ACTUAL_063_CONTROL_REPORT")
    good=launch(launcher,"task-intent-review",*args,"--use-reviewed-sha256",sha(external.stdout),cwd=after)
    positive=accepted(good)
    need(positive.get("status")=="UNSENT" and all(positive.get(k) is False for k in SAFETY),"VALID_063_CONTROL")
    before_rejection=capture(root)
    p=launch(launcher,"task-intent-review",*args,"--use-reviewed-sha256",sha(outputs[0]),cwd=after)
    need(p.returncode==2 and not p.stderr and row(p.stdout)==ADOPT_HOLD,"LOCAL_RESULT_CANNOT_ADOPT")
    need(capture(root)==before_rejection and [capture(p) for p in (work,old_work)]==snapshots
         and all(not os.path.lexists(p) for j in jobs for p in j[:3]) and checkout_unavailable(a.checkout_probe),
         "FINAL_NO_MUTATION")
    return {"status":"DF107_LOCAL_WORKSPACE_REVISION_REVIEW_PASS","ordinary":True,"source_free":True,
            "external_verify_before_run":True,"old_external_oracle_sha256":ORACLE_PIN,
            "independent_comparison_match":2,"local_consistency_only":True,"originals_and_capsules_absent":True,
            "external_old_adoption_pin_accepted_control":True,"local_result_pin_rejected_for_adoption":True,
            "observed_workspace_unchanged":True,"formal_acceptance":False,"bundle_sha256":a.sha256,
            "installer_sha256":a.installer_sha256}


def exercise(a):
    global PHASE
    PHASE = "HOST_SCOPE"
    need(os.environ.get("GITHUB_ACTIONS") == "true" and
         os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted" and
         os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow" and
         os.environ.get("GITHUB_EVENT_NAME") == "push" and
         os.environ.get("GITHUB_REF") == "refs/heads/work/w06-local-workspace-revision-review-107" and
         os.environ.get("GITHUB_SHA") == a.candidate_commit, "HOST_SCOPE")
    need(all(re.fullmatch(r"[0-9a-f]{64}", x) for x in (a.sha256,a.installer_sha256)) and
         re.fullmatch(r"[0-9a-f]{40}", a.candidate_commit) and
         a.package_label == "distillflow-personal-cloud@0.85.0", "FIXED_INPUT")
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
    PHASE="LINUX_BEFORE_READ_OR_WRITE"
    choose=a.scratch/"not-supported-private-root"
    choose.mkdir(mode=0o700)
    changed=put(a.scratch/"revised.txt",b"Goal: Linux no review.\nRequirement: Keep the fixture untouched.\n")
    before=capture(a.scratch)
    review_hold(launcher,a.scratch,*review_args(choose,"3c532e4f-abc2-40dc-a129-7fa2efe2b2eb",changed,
                                                sha(changed.read_bytes())))
    need(capture(a.scratch)==before and checkout_unavailable(a.checkout_probe),"LINUX_NOT_MUTATED")
    return {"status":"DF107_LINUX_REFUSAL_PASS","ordinary":True,"source_free":True,
            "external_verify_before_run":True,"not_supported":"WINDOWS_ONLY","observed_workspace_unchanged":True,
            "bundle_sha256":a.sha256,"installer_sha256":a.installer_sha256}


def main():
    p=argparse.ArgumentParser(allow_abbrev=False)
    for name in ("installer","bundle","scratch","checkout-probe"):
        p.add_argument("--"+name,type=Path,required=True)
    for name in ("sha256","installer-sha256","package-label","candidate-commit"):
        p.add_argument("--"+name,required=True)
    p.add_argument("--oracle-bundle",type=Path)
    a=p.parse_args()
    try:
        proof = exercise(a)
    except (Hold,OSError,ValueError,KeyError,TypeError,RuntimeError,subprocess.SubprocessError,zipfile.BadZipFile) as e:
        detail = str(e) if isinstance(e,Hold) else type(e).__name__
        code = getattr(e,"winerror",None) or getattr(e,"errno",None) or 0
        print(f"DF107_HOLD:{PHASE}:{detail}:{FAULT}:{code:d}",file=sys.stderr)
        return 2
    print(json.dumps(proof,sort_keys=True,separators=(",",":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
