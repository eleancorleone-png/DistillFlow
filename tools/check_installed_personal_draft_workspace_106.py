"""106 hosted witness: explicit save and no-pin reopen of ordinary personal offline drafts."""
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


def windows_exercise(a,launcher,work):
    global PHASE,FAULT
    import base64
    root=a.scratch/"local-draft-proof"
    root.mkdir()
    caller,receiver,moved,refs,selected=(root/n for n in ("caller","receiver","moved","oracles","selected"))
    for p in (caller,receiver,moved,refs,selected): p.mkdir()
    w106=a.wrong_owner_root
    need(w106 is not None and w106.parent == a.scratch and
         w106.name == "wrong-owner-106","WRONG_OWNER_FIXTURE_REQUIRED")
    plain(w106,directory=True)
    before_install=capture(work)
    sid=current_windows_sid(root)
    folders=tuple(root/n for n in ("project-a","project-b"))
    empty,broad,occupied=(root/n for n in ("declined","broad","occupied"))
    for p in (*folders,empty,occupied): private(p,sid)
    private(broad,sid,unsafe=True)
    sources=tuple(caller/("task-"+str(i)+".txt") for i in range(2))
    for path,raw in zip(sources,TASKS): path.write_bytes(raw)
    PHASE="GATHER_EXACT_058_SELECTED_CAPSULES"
    old_oracles=tuple(byte_oracle(launcher,caller,p,r) for p,r in zip(sources,TASKS))
    need(all(wire.endswith(b"\r\n") for wire,_ in old_oracles),"NATIVE_WINDOWS_CRLF")
    direct_a,native_a=old_oracles[0]
    native_b_wire,native_b=old_oracles[1]
    # The second selected input is a previously accepted LF-framed capsule, not regenerated by save.
    selected_b=native_b_wire[:-2]+b"\n"
    oracles=((direct_a,native_a),(selected_b,native_b))
    need(direct_a != selected_b and direct_a.endswith(b"\r\n")
         and selected_b.endswith(b"\n") and not selected_b.endswith(b"\r\n"),"DISTINCT_WIRE_FRAMING")
    capsules=(selected/"prior-a.json",selected/"prior-b.json")
    pins=[]
    for p,(wire,native) in zip(capsules,oracles):
        with p.open("xb") as f:
            need(f.write(wire)==len(wire),"EXPLICIT_SELECTED_CAPSULE")
        pins.append(sha(p.read_bytes()))
        need(pins[-1] == sha(wire),"INDEPENDENT_OUTSIDE_PIN")
        m=launch(launcher,"task-intent-prepare","--draft-capsule",p,
                 "--draft-capsule-sha256",pins[-1],cwd=caller)
        need(accepted(m)==native,"SELECTED_FRAMING_MATCHES_091")
    for source in sources:
        source.rename(moved/source.name)
    need(all(not os.path.lexists(p) for p in sources),"ORIGINAL_PATHS_GONE_BEFORE_SAVES")
    bad=selected/"malformed-capsule.json"
    bad.write_bytes(b"not a capsule\n")
    protected=(root,work,w106)

    PHASE="DECLINED_UNSAFE_WRONG_OWNER_CREATE"
    assert_hold(launcher,caller,protected,"create","--directory",empty)
    assert_hold(launcher,caller,protected,"create","--directory",broad,"--confirm-create")
    assert_hold(launcher,caller,protected,"create","--directory",w106,"--confirm-create")
    PHASE="EXPLICIT_CREATE_AND_NO_CONSENT_SAVE"
    ia,ib=(created(launcher,caller,p) for p in folders)
    need(ia != ib,"DISTINCT_PROJECT_IDS")
    assert_hold(launcher,caller,protected,"create","--directory",folders[0],"--confirm-create")
    canceled=save_opts(folders[0],ia,capsules[0],pins[0],approve=False)
    assert_hold(launcher,caller,protected,*canceled)
    no_selected_read(launcher,caller,capsules[0],*canceled)
    assert_hold(launcher,caller,protected,*open_opts(folders[0],ia))
    wrong_project=save_opts(folders[0],ib,capsules[0],pins[0])
    assert_hold(launcher,caller,protected,*wrong_project)
    no_selected_read(launcher,caller,capsules[0],*wrong_project)
    assert_hold(launcher,caller,protected,*save_opts(folders[0],ia,bad,sha(bad.read_bytes())))
    assert_hold(launcher,caller,protected,*save_opts(folders[0],ia,capsules[0],"0"*64))

    PHASE="RESERVED_AND_MANAGED_CAPSULES_BEFORE_READ"
    reserved_root=root/"reserved-fixture"
    managed=root/"managed-fixture"
    reserved_root.mkdir()
    managed.mkdir()
    reserved=reserved_root/DRAFT_FILE
    (managed/".distillflow").mkdir()
    under_marker=managed/"otherwise-valid.json"
    for selected_fixture in (reserved,under_marker):
        selected_fixture.write_bytes(oracles[0][0])
        rejected=save_opts(folders[0],ia,selected_fixture,pins[0])
        assert_hold(launcher,caller,protected,*rejected)
        no_selected_read(launcher,caller,selected_fixture,*rejected)

    PHASE="OCCUPIED_RECORD_NO_OVERWRITE"
    occupied_identity=created(launcher,caller,occupied)
    shadow=occupied/DRAFT_FILE
    shadow.write_bytes(b"inert fixture deliberately occupied; do not overwrite")
    assert_hold(launcher,caller,protected,*save_opts(occupied,occupied_identity,capsules[0],pins[0]))

    PHASE="TWO_SEPARATE_EXPLICIT_SAVES"
    for folder,ident,capsule,pin,(wire,expected) in zip(folders,(ia,ib),capsules,pins,oracles):
        prior=capture(root)
        parent_marker=(folder/PROJECT_FILE).read_bytes()
        save_result=run_draft(launcher,caller,*save_opts(folder,ident,capsule,pin))
        if save_result.returncode != 0 or save_result.stderr:
            code=save_result.stderr.rstrip(b"\r\n")
            status=("HOLD" if code==HOLD else "WRITE_UNKNOWN" if
                    code==b"PERSONAL_DRAFT_WORKSPACE_WRITE_UNKNOWN" else "OTHER")
            entries={path.name for path in folder.iterdir()}
            stage=any(name.startswith(".df-personal-offline-pending-") for name in entries)
            draft_file=DRAFT_FILE in entries
            FAULT=f"{status}_STAGE_{int(stage)}_DRAFT_{int(draft_file)}"
        draft=accepted(save_result)
        need(draft == {"status":"LOCAL_DRAFT_SAVED","project_id":ident,"scope":SCOPE,
                        "draft_sha256":sha(wire)},"EXACT_SAVE_RECEIPT")
        after=capture(root)
        allowed_directory=folder.relative_to(root).as_posix()
        allowed_file=(folder/DRAFT_FILE).relative_to(root).as_posix()
        # Creation affects the chosen parent directory stamp and one expected leaf only.
        need(set(after)==set(prior)|{allowed_file} and all(
             prior[key] == after[key] for key in prior if key != allowed_directory)
             and (folder/PROJECT_FILE).read_bytes() == parent_marker
             and {p.name for p in folder.iterdir()} == {PROJECT_FILE,DRAFT_FILE},"SAVE_ONLY_CHOSEN_LEAF")
    assert_hold(launcher,caller,protected,*save_opts(folders[0],ia,capsules[1],pins[1]))

    PHASE="MOVED_SOURCE_FRESH_READ"
    need(all(not os.path.lexists(p) for p in sources),"ORIGINAL_PATHS_GONE")
    for capsule,pin,native in zip(capsules,pins,(item[1] for item in oracles)):
        need(sha(capsule.read_bytes()) == pin,"UNCHANGED_INDEPENDENT_CAPSULE_PIN")
        actual=launch(launcher,"task-intent-prepare","--draft-capsule",capsule,
                      "--draft-capsule-sha256",pin,cwd=receiver)
        need(accepted(actual)==native,"091_AFTER_ORIGINAL_GONE")
    for index,path in enumerate((*capsules,reserved,under_marker)):
        path.rename(moved/("capsule-"+str(index)+".json"))
    need(all(not os.path.lexists(p) for p in (*sources,*capsules,reserved,under_marker)),
         "ORIGINAL_AND_SELECTED_CAPSULE_PATHS_GONE")
    before=capture(root)
    for folder,identity,(wire,native) in zip(folders,(ia,ib),oracles):
        opened=accepted(run_draft(launcher,receiver,*open_opts(folder,identity)))
        need(opened == {"status":"LOCAL_DRAFT_OPENED","project_id":identity,"scope":SCOPE,
                        "draft_sha256":sha(wire),"draft_size":len(wire),
                        "draft_capsule_b64":base64.b64encode(wire).decode("ascii"),"draft":native}
             and capture(root) == before,"FRESH_EXACT_DRAFT_NO_PIN_NO_WRITE")
    assert_hold(launcher,receiver,protected,*open_opts(folders[0],ib))
    assert_hold(launcher,receiver,protected,*open_opts(folders[0],ia),"--sha256",sha(oracles[0][0]))

    PHASE="UNSAFE_LEAF_ACL_REFUSED_BEFORE_READ"
    pa,pb=(folders[i]/DRAFT_FILE for i in range(2))
    windows_tool("icacls.exe",pb,"/grant:r","*S-1-5-11:(R)",cwd=root)
    try:
        before_acl=windows_tool("icacls.exe",pb,cwd=root)
        assert_hold(launcher,receiver,protected,*open_opts(folders[1],ib))
        no_selected_read(launcher,receiver,pb,*open_opts(folders[1],ib))
        need(windows_tool("icacls.exe",pb,cwd=root)==before_acl,"PRODUCT_DID_NOT_REPAIR_LEAF_ACL")
    finally:
        windows_tool("icacls.exe",pb,"/remove:g","*S-1-5-11",cwd=root)
    PHASE="COPIED_RECORD_AND_CORRUPTION"
    valid_b=pb.read_bytes()
    pb.write_bytes(pa.read_bytes())
    assert_hold(launcher,receiver,protected,*open_opts(folders[1],ib))
    raw_a=pa.read_bytes()
    need(raw_a.startswith(b"{"),"CANONICAL_RECORD_TEST_INPUT")
    pa.write_bytes(b"["+raw_a[1:])
    assert_hold(launcher,receiver,protected,*open_opts(folders[0],ia))
    # Copy both records before any positive/path assumptions: matching ID is still bound to old object.
    copied=root/"copied-project-object"
    private(copied,sid)
    (copied/PROJECT_FILE).write_bytes((folders[1]/PROJECT_FILE).read_bytes())
    (copied/DRAFT_FILE).write_bytes(valid_b)
    assert_hold(launcher,receiver,protected,*open_opts(copied,ib))

    PHASE="FINAL_ORDINARY_SCOPE"
    need(capture(work) == before_install and not list(receiver.iterdir())
         and all(not os.path.lexists(p) for p in (*sources,*capsules,reserved,under_marker))
         and checkout_unavailable(a.checkout_probe),
         "INSTALLED_OR_CALLER_STATE_CHANGED")
    return {"status":"DF106_INSTALLED_PERSONAL_DRAFT_WORKSPACE_PASS","ordinary":True,
            "source_free":True,"external_verify_before_run":True,"distinct_projects":2,
            "drafts_exact_058_and_091":2,"full_capsule_pins":2,"exact_wire_framings":["CRLF","LF"],
            "fresh_no_pin_reopens":2,"authorized_save_no_overwrite":True,
            "original_paths_absent":True,"external_capsule_paths_absent":True,
            "wrong_owner_and_unsafe_root_denied":True,"unsafe_leaf_acl_denied_before_read":True,
            "reserved_and_managed_capsules_denied_before_read":True,
            "copied_and_corrupted_envelopes_denied":True,"observed_eligible_writes_only":True,"no_read_on_decline_audited":True,
            "wrong_project_before_read_audited":True,
            "local_consistency_only":True,"formal_acceptance":False,"bundle_sha256":a.sha256,
            "installer_sha256":a.installer_sha256}


def exercise(a):
    global PHASE
    PHASE = "HOST_SCOPE"
    need(os.environ.get("GITHUB_ACTIONS") == "true" and
         os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted" and
         os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow" and
         os.environ.get("GITHUB_EVENT_NAME") == "push" and
         os.environ.get("GITHUB_REF") == "refs/heads/work/v1-ordinary-local-draft-workspace-106" and
         os.environ.get("GITHUB_SHA") == a.candidate_commit, "HOST_SCOPE")
    need(all(re.fullmatch(r"[0-9a-f]{64}", x) for x in (a.sha256,a.installer_sha256)) and
         re.fullmatch(r"[0-9a-f]{40}", a.candidate_commit) and
         a.package_label == "distillflow-personal-cloud@0.84.0", "FIXED_INPUT")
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
    PHASE="LINUX_BEFORE_WRITE"
    choose=a.scratch/"not-supported-private-root"
    choose.mkdir(mode=0o700)
    selected=a.scratch/"synthetic-input.txt"
    selected.write_bytes(TASKS[0])
    identity="3c532e4f-abc2-40dc-a129-7fa2efe2b2eb"
    for args in (["create","--directory",str(choose),"--confirm-create"],
                 save_opts(choose,identity,selected,sha(TASKS[0])),open_opts(choose,identity)):
        assert_hold(launcher,a.scratch,(choose,work),*args)
    no_selected_read(launcher,a.scratch,selected,*save_opts(choose,identity,selected,sha(TASKS[0])))
    need(not list(choose.iterdir()) and selected.read_bytes()==TASKS[0]
         and checkout_unavailable(a.checkout_probe),"LINUX_NOT_MUTATED")
    return {"status":"DF106_LINUX_REFUSAL_PASS","ordinary":True,"source_free":True,
            "external_verify_before_run":True,"not_supported":"WINDOWS_ONLY","observed_workspace_unchanged":True,
            "bundle_sha256":a.sha256,"installer_sha256":a.installer_sha256}


def main():
    p=argparse.ArgumentParser(allow_abbrev=False)
    for name in ("installer","bundle","scratch","checkout-probe"):
        p.add_argument("--"+name,type=Path,required=True)
    for name in ("sha256","installer-sha256","package-label","candidate-commit"):
        p.add_argument("--"+name,required=True)
    p.add_argument("--wrong-owner-root",type=Path)
    a=p.parse_args()
    try:
        proof = exercise(a)
    except (Hold,OSError,ValueError,KeyError,TypeError,RuntimeError,subprocess.SubprocessError,zipfile.BadZipFile) as e:
        detail = str(e) if isinstance(e,Hold) else type(e).__name__
        code = getattr(e,"winerror",None) or getattr(e,"errno",None) or 0
        print(f"DF106_HOLD:{PHASE}:{detail}:{FAULT}:{code:d}",file=sys.stderr)
        return 2
    print(json.dumps(proof,sort_keys=True,separators=(",",":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
