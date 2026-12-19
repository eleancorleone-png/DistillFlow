"""105 hosted witness: real retained offline draft browser review."""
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


HOLD = b"WORKSPACE_DRAFT_REVIEW_HOLD"
TASK = ("Goal: Reconcile harbor sample 105 / dusk.\r\n"
        "Requirement: Keep the west card and report 17 ms.\r\n"
        "Inference: Treat the <span id=\"draft-inert-105\">cyan</span> & amber tags as notes.\r\n").encode("utf-8")
AUDIT = """
import ast,os,runpy,subprocess,sys
from pathlib import Path
class UnexpectedAction(BaseException): pass
launcher=Path(sys.argv[1]).resolve(strict=True)
root=launcher.parent.parent
selected=os.path.normcase(os.path.abspath(sys.argv[2]))
check_selected=sys.argv[2] != '-'
expected=int(sys.argv[3])
raw=sys.argv[4:]
observed=0
allowed={'SYSTEMROOT','WINDIR','SYSTEMDRIVE','TEMP','TMP','USERPROFILE','LOCALAPPDATA'}
env={k:v for k,v in os.environ.items() if k.upper() in allowed}
bootstrap=None
if expected:
    tree=ast.parse(launcher.read_bytes())
    values=[node.value for node in tree.body if isinstance(node, ast.Assign)
            and any(isinstance(t,ast.Name) and t.id=='_BOOTSTRAP' for t in node.targets)]
    if len(values)!=1 or not isinstance(values[0],ast.Constant) or type(values[0].value) is not str:
        raise UnexpectedAction('verified installed bootstrap shape')
    bootstrap=values[0].value
def guard(event,args):
    if event in ('socket.bind','socket.connect','subprocess.Popen','os.system','os.exec','os.posix_spawn'):
        raise UnexpectedAction('negative branch attempted transport or process')
    if check_selected and event=='open' and isinstance(args[0],(str,bytes)):
        if os.path.normcase(os.path.abspath(os.fsdecode(args[0])))==selected:
            raise UnexpectedAction('Linux refusal read selected capsule')
def verified_hop(argv,**kwargs):
    global observed
    if (expected!=1 or observed or bootstrap is None or argv !=
        [sys.executable,'-I','-B','-S','-c',bootstrap,str(root),*raw]
        or kwargs != {'stdin':subprocess.DEVNULL,'env':env,'check':False}):
        raise UnexpectedAction('unexpected bootstrap invocation')
    observed+=1
    prior_argv,prior_path,prior_env=sys.argv,sys.path[:],dict(os.environ)
    try:
        sys.argv=['-c',str(root),*raw]
        os.environ.clear()
        os.environ.update(env)
        try:
            exec(compile(bootstrap,'<verified installed bootstrap>','exec'),
                 {'__name__':'__main__','__package__':None,'__spec__':None})
        except SystemExit as e:
            if type(e.code) is not int:
                raise UnexpectedAction('unexpected bootstrap exit') from None
            return subprocess.CompletedProcess(argv,e.code)
        return subprocess.CompletedProcess(argv,0)
    finally:
        sys.argv=prior_argv
        sys.path[:]=prior_path
        os.environ.clear()
        os.environ.update(prior_env)
sys.addaudithook(guard)
subprocess.run=verified_hop
sys.argv=[str(launcher),*raw]
try:
    runpy.run_path(str(launcher),run_name='__main__')
except SystemExit:
    if observed != expected:
        raise UnexpectedAction('missing expected bootstrap hop') from None
    raise
if observed != expected:
    raise UnexpectedAction('missing expected bootstrap hop')
"""


def no_listener(launcher,cwd,args,*,no_open=None,nested=False):
    def refused(proc):
        return proc.returncode == 2 and proc.stdout == b"" and proc.stderr in (
            HOLD+b"\n",HOLD+b"\r\n")
    need(refused(launch(launcher,*args,cwd=cwd)),"NATIVE_REFUSAL")
    probe = subprocess.run([sys.executable,"-I","-B","-S","-c",AUDIT,str(launcher),
                            str(no_open) if no_open else "-",str(int(nested)),*map(str,args)],
                           cwd=cwd,stdin=subprocess.DEVNULL,capture_output=True,timeout=30)
    need(refused(probe),"REFUSED_BEFORE_LISTENER_OR_SPAWN")


def cli_record(launcher,cwd,*args):
    p = launch(launcher,"task-intent-prepare",*args,cwd=cwd)
    need(p.returncode == 0 and not p.stderr,"NATIVE_DRAFT_CLI")
    return p.stdout,row(p.stdout)


def canonical(obj):
    return json.dumps(obj,ensure_ascii=False,allow_nan=False,sort_keys=True,
                      separators=(",",":")).encode("utf-8")


def draft_opts(cap,pin):
    return ["--draft-capsule",str(cap),"--draft-capsule-sha256",pin]


def no_canaries(text,canaries):
    return not any(x in text for x in canaries)


def browser_check(launcher,cwd,browser_root,opts,canaries,observed,source_pin,request_pin):
    global PHASE,FAULT
    import importlib.util
    from http.client import HTTPConnection
    from urllib.parse import urlsplit
    sibling=Path(__file__).with_name("check_personal_cloud_workspace_preview.py")
    spec=importlib.util.spec_from_file_location("_df105_browser_helper",sibling)
    need(spec is not None and spec.loader is not None,"FIXED_BROWSER_HELPER")
    ui=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ui)
    metadata={}
    try:
        with ui.browser(browser_root,metadata) as driver:
            PHASE="PRODUCT_LOOPBACK_START"
            child=subprocess.Popen([sys.executable,"-I","-B","-S",str(launcher),"workspace","--review-draft",*opts],
                cwd=cwd,env={k:v for k,v in os.environ.items() if k.upper() in ui.RUNTIME},
                stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0)
            try:
                line=ui.lines(child.stdout)
                url,pair=line(),line()
                need(re.fullmatch(r"http://127\.0\.0\.1:\d{4,5}/",url)
                     and 1024 < urlsplit(url).port < 65536
                     and re.fullmatch(r"PAIR [0-9a-f]{16}",pair),"WIRE_READY")
                code=pair[5:]
                secrets=(*canaries,code)
                port=urlsplit(url).port
                def request(method,path,body=None):
                    c=HTTPConnection("127.0.0.1",port,timeout=8)
                    try:
                        h={} if body is None else {"Origin":url[:-1],"Content-Type":"application/x-www-form-urlencoded"}
                        c.request(method,path,body=body,headers=h)
                        r=c.getresponse()
                        data=r.read(32769).decode("utf-8")
                        need(len(data.encode("utf-8")) <= 32768
                             and r.getheader("Cache-Control") == "no-store, max-age=0"
                             and not r.getheader("Set-Cookie"),"LOOPBACK_HEADERS")
                        return r.status,data
                    finally:
                        c.close()
                PHASE="NO_PAIR_AND_WRONG_PAIR"
                state,raw=request("GET","/")
                page=ui.Markup(raw.encode("utf-8"))
                need(state == 200 and page.forms == {"/pair"} and {"code","pair"} <= page.ids
                     and "retained-draft-review" not in page.ids and no_canaries(raw,secrets),
                     "UNPAIRED_GENERIC_HTTP")
                alternate=("0" if code[0] != "0" else "1") + code[1:]
                state,raw=request("POST","/pair","code="+alternate)
                need(state == 403 and no_canaries(raw,(*secrets,alternate)),"WRONG_PAIR_GENERIC_HTTP")
                driver.call("POST","/url",{"url":url})
                need(no_canaries(driver.prop("body","textContent"),secrets),"UNPAIRED_FIREFOX")
                PHASE="FIREFOX_SELECTED_DRAFT"
                driver.call("POST",driver.element("#code")+"/value",{"text":code})
                driver.click("pair","配对")
                need(bool(driver.text("#retained-draft-review"))
                     and driver.text("#task-instruction-status") == "UNSENT"
                     and driver.text("#task-source-sha256") == source_pin
                     and driver.text("#task-instruction-sha256") == request_pin,"PAIRED_STATUS_AND_PINS")
                def elements(css):
                    return driver.call("POST","/elements",{"using":"css selector","value":css})
                need(len(elements("[id^='task-draft-record-']")) == len(observed),"EXACT_DISPLAY_COUNT")
                for i,item in enumerate(observed):
                    role=driver.call("GET",driver.element("#task-draft-record-"+str(i))+"/attribute/data-role")
                    text=driver.prop("#task-draft-text-"+str(i),"textContent")
                    need(role == item["role"] and text == item["text"],"EXACT_NATIVE_ROLE_TEXT")
                need(len(elements("form")) == len(elements("form[method='post'][action='/stop']")) == 1
                     and len(elements("button")) == 1
                     and not elements("#task-reference, #task-reference-sha256, #draft-inert-105, a, script, iframe, "
                                      "object, embed, textarea, [contenteditable], [download]")
                     and driver.call("GET","/cookie") == [],"PAIRED_INERT_SCOPE")
                visible=driver.prop("body","textContent")
                disallowed=tuple(x for x in canaries if x not in
                                 {source_pin,request_pin,*(z["text"] for z in observed)})
                current=driver.call("GET","/url")
                need(current in (url,url+"pair") and no_canaries(current,secrets)
                     and no_canaries(visible,disallowed),"NO_CONTAINER_PATH_OR_PINS_IN_URL")
                PHASE="CLEAN_PANEL_EXIT"
                driver.click("stop","停止")
                ui.closed(child,url,0)
                try:
                    line()  # same queue as readiness; never race the reader thread
                except ui.Held as exc:
                    need(str(exc) == "START_ENDED","NO_EXTRA_CONSOLE_STDOUT")
                else:
                    raise Hold("NO_EXTRA_CONSOLE_STDOUT")
                need(child.stderr.read(4097) == b"","NO_CONSOLE_STDERR")
            finally:
                need(ui.stop_child(child),"WORKSPACE_TREE_CLEANUP")
    except ui.Held as exc:
        label=str(exc)
        FAULT=label if re.fullmatch(r"[A-Z0-9_]{1,65}",label) else "FIREFOX_HELPER_HOLD"
        raise Hold("FIREFOX_WITNESS") from None
    need(metadata.get("driver_cleanup") in ("SESSION_DELETED_TREE_STOPPED","TREE_STOPPED"),"FIREFOX_CLEANUP")


def exercise(a):
    global PHASE
    PHASE = "HOST_SCOPE"
    need(os.environ.get("GITHUB_ACTIONS") == "true" and
         os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted" and
         os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow" and
         os.environ.get("GITHUB_EVENT_NAME") == "push" and
         os.environ.get("GITHUB_REF") == "refs/heads/work/w12-installed-offline-draft-review-105" and
         os.environ.get("GITHUB_SHA") == a.candidate_commit, "HOST_SCOPE")
    need(all(re.fullmatch(r"[0-9a-f]{64}", x) for x in (a.sha256,a.installer_sha256)) and
         re.fullmatch(r"[0-9a-f]{40}", a.candidate_commit) and
         a.package_label == "distillflow-personal-cloud@0.83.0", "FIXED_INPUT")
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

    PHASE = "EXTERNAL_VERIFY_BEFORE_TARGET"
    work,target=create_workspace(a.scratch,"install",a)
    need(target not in a.installer.parents,"EXTERNAL_TRUSTED_LAUNCHER")
    verify(a,work,success=match)
    installed_before=capture(work)
    launcher=target/"preview"/"launch.py"
    case=a.scratch/"draft-witness"
    case.mkdir(mode=0o700)
    caller,receiver,moved=(case/x for x in ("exporter","reviewer","moved"))
    for x in (caller,receiver,moved):
        x.mkdir(mode=0o700)
    original=caller/"source-105.txt"
    original.write_bytes(TASK)

    PHASE="EXPLICIT_058_EXPORT"
    source_pin=sha(TASK)
    file_opts=["--file",str(original),"--sha256",source_pin]
    baseline_wire,baseline=cli_record(launcher,caller,*file_opts)
    retained_wire,retained=cli_record(launcher,caller,*file_opts,"--retain-draft")
    import base64
    need(retained == {"schema":"DF-LOCAL-DRAFT/1","source_b64":base64.b64encode(TASK).decode("ascii"),
                      "source_sha256":source_pin,"prepared_sha256":sha(canonical(baseline))}
         and retained_wire == canonical(retained)+os.linesep.encode("ascii"),"NATIVE_058_EXACT_OUTPUT")
    capsule=case/"explicit-export-105.json"
    with capsule.open("xb") as f:
        need(f.write(retained_wire) == len(retained_wire),"EXPLICIT_WITNESS_RETENTION")
    pin=sha(capsule.read_bytes())
    need(pin == sha(retained_wire),"INDEPENDENT_COMPLETE_BYTE_PIN")
    original.rename(moved/original.name)
    need(not os.path.lexists(original) and not list(caller.iterdir()),"ORIGINAL_PATH_MOVED_AFTER_EXIT")
    opts=draft_opts(capsule,pin)

    PHASE="FRESH_091_ORACLE"
    read_wire,native=cli_record(launcher,receiver,*opts)
    safety=("dispatch","release","execution_eligible","formal_acceptance")
    need(read_wire == baseline_wire and native == baseline and native.get("status") == "UNSENT"
         and native.get("origin") == "UNVERIFIED" and native.get("selected_sha256") == source_pin
         and all(native.get(key) is False for key in safety),"NATIVE_091_UNSENT")
    request=native["instruction_request"]
    raw_request=base64.b64decode(request["original_b64"],validate=True)
    request_pin=sha(raw_request)
    record=row(raw_request)
    rows=record["records"]
    need(request.get("sha256") == request_pin and request.get("source_sha256") == source_pin
         and record.get("source_sha256") == source_pin
         and [x.get("role") for x in rows] == ["goal","confirmed","inferred"],"NATIVE_ROLES_AND_DIGESTS")
    canaries=(pin,source_pin,request_pin,capsule.name,original.name,
              retained["source_b64"],request["original_b64"],*(x["text"] for x in rows))

    PHASE="PRELISTEN_NEGATIVES"
    bad=case/"malformed-105.json"
    bad.write_bytes(retained_wire[:-len(os.linesep)-1]+b" }"+os.linesep.encode("ascii"))
    bad_pin=sha(bad.read_bytes())
    forged=case/"wrong-inner-105.json"
    forged.write_bytes(canonical(dict(retained,prepared_sha256="0"*64))+os.linesep.encode("ascii"))
    ordinary=["workspace","--review-draft"]
    fixtures=capture(case)
    for arguments in (draft_opts(capsule,"0"*64),draft_opts(bad,bad_pin),
                      draft_opts(forged,sha(forged.read_bytes()))):
        no_listener(launcher,receiver,[*ordinary,*arguments],nested=(os.name=="nt"))
    no_listener(launcher,receiver,[*ordinary,*opts,"--preview-task"])
    if os.name == "nt":
        PHASE="FIREFOX_NATIVE"
        browser_root=a.scratch/"browser-profile-105"
        browser_root.mkdir(mode=0o700)
        browser_check(launcher,receiver,browser_root,opts,canaries,rows,source_pin,request_pin)
        status="DF105_INSTALLED_OFFLINE_DRAFT_REVIEW_PASS"
        browser="WINDOWS_FIREFOX_REAL_PAIR_AND_STOP"
    else:
        PHASE="LINUX_NO_UI"
        no_listener(launcher,receiver,[*ordinary,*opts],no_open=capsule)
        status="DF105_LINUX_REFUSAL_PASS"
        browser="NOT_RUN_NOT_APPLICABLE"
    PHASE="UNCHANGED_SCOPE"
    need(capture(case) == fixtures and capture(work) == installed_before
         and not os.path.lexists(original) and not list(receiver.iterdir())
         and checkout_unavailable(a.checkout_probe),"OBSERVED_FILES_UNCHANGED")
    return {"status":status,"ordinary":True,"source_free":True,"external_verify_before_run":True,
            "prior_exporter_exited":True,"original_path_absent":True,"native_roles":len(rows),
            "native_status":"UNSENT","browser":browser,"prelisten_negatives":4,
            "workspace_observed_unchanged":True,"protected_scope_observed_only":True,
            "actual_models":False,"formal_acceptance":False,"bundle_sha256":a.sha256,
            "installer_sha256":a.installer_sha256}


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
        print(f"DF105_HOLD:{PHASE}:{detail}:{FAULT}:{code:d}",file=sys.stderr)
        return 2
    print(json.dumps(proof,sort_keys=True,separators=(",",":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
