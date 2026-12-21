"""One case, ordinary-account verified installed 172 and a test-only VS Code reader."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from uuid import uuid4

from check_windows_installed_two_decision_revision_result_171 import after_keep, REVIEW
from check_windows_installed_guided_keep_161 import worker as prepare

BASE = "1fad667d04c37c18898d849a3f14e9a310440db6"
BRANCH = "refs/heads/work/w09-one-shot-synthetic-vscode-dual-read-174"
EDITOR_PIN = "687df4b5cb1ba3858099dbeabe15e1b2b564ceae2b9533c59fcc709aa5b6806f"
HOST_COMMIT = "5333c1dd678257d8b3d71cbd683e0923ad2d3d0d"
EXPECTED = dict(status="LOCAL_PREVIEW_ONLY", current="REVISION", draft_status="UNSENT",
                intent=[dict(role="goal",text="Count synthetic lantern tags."),
                        dict(role="confirmed",text="Keep the north stack first."),
                        dict(role="confirmed",text="Keep the west stack last.")])


def run_host(*, here, a, known, phase, launcher, project, common, binding, original_mat, revision_record,
             original_draft, result_new, seal_snapshot):
    need = known.need
    phase("HOST_STAGE")
    stage = a.scratch/"editor-trial"
    known.private(stage,a.sid)
    caller = stage/"caller"
    caller.mkdir()
    assets = here/"editor"
    ext = here/"editor-extension"
    code = assets/"Code.exe"
    product_json = assets/HOST_COMMIT[:10]/"resources"/"app"/"product.json"
    need(known.sha(code.read_bytes())==EDITOR_PIN and
         known.row(product_json.read_bytes())["commit"]==HOST_COMMIT,"EXACT_VSCODE_HOST")
    need({p.name for p in ext.iterdir()}=={"package.json","extension.cjs","test.cjs"},"FIXED_EDITOR_EXT")
    sids = known.current_windows_sid(caller)
    need(sids==a.sid and known.checkout_unavailable(a.checkout_probe),"ORDINARY_HOST_SCOPE")
    before = known.capture(project)
    ids = tuple(p.lstat().st_ino for p in (original_draft, original_mat, revision_record, result_new))
    need(before==seal_snapshot, "PROJECT_AFTER_INPUT_RELOCATION")
    profile, extensions = stage/"profile", stage/"extensions"
    profile.mkdir()
    extensions.mkdir()
    (profile/"User").mkdir()
    with (profile/"User"/"settings.json").open("xb") as f:
        f.write(known.canonical({"telemetry.telemetryLevel":"off","update.mode":"none",
          "extensions.autoUpdate":False,"workbench.startupEditor":"none"}))
    # Only server reads this private disposable file. UI gets its generic
    # caller directory and interpreter, never actual selection or digests.
    config = dict(launcher=str(launcher), project=str(project), locator=common+["--expected-review-sha256", REVIEW],
                  revised_binding=binding, first_run=os.environ.get("GITHUB_RUN_ATTEMPT"),
                  workflow_pin=os.environ.get("GITHUB_SHA"))
    with (caller/"controller.json").open("xb") as f:
        raw=known.canonical(config)+b"\n"
        need(f.write(raw)==len(raw),"CONTROL_FILE_WRITE")
    env={k:os.environ[k] for k in ("SystemRoot","WINDIR","SystemDrive","GITHUB_ACTIONS",
        "RUNNER_ENVIRONMENT","GITHUB_REPOSITORY","GITHUB_EVENT_NAME","GITHUB_REF",
        "GITHUB_SHA","GITHUB_RUN_ATTEMPT","TEMP","TMP","APPDATA","LOCALAPPDATA","USERPROFILE") if k in os.environ}
    need(env.get("GITHUB_RUN_ATTEMPT")=="1" and env.get("GITHUB_REF")==BRANCH,"EXACT_FIRST_ACTUAL_RUN")
    env["PATH"]=str(Path(env["SystemRoot"])/"System32")
    env["DF_EDITOR_FIXTURE"]=str(caller)
    env["DF_EDITOR_PYTHON"]=sys.executable
    args=[str(code),"--new-window","--skip-welcome","--skip-release-notes",
          f"--user-data-dir={profile}",f"--extensions-dir={extensions}",
          f"--extensionDevelopmentPath={ext}",f"--extensionTestsPath={ext/'test.cjs'}"]
    phase("HOST_RUN_AND_RECEIPT")
    with subprocess.Popen(args,env=env,cwd=caller,shell=False,close_fds=True,
                          stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as host:
        try:
            status=host.wait(timeout=115)
        except subprocess.TimeoutExpired:
            host.kill()
            host.wait(timeout=8)
            raise ValueError("HOST_TERMINAL_UNKNOWN") from None
    def read(name, limit):
        path=caller/name
        info=path.lstat()
        need(0<info.st_size<=limit and info.st_nlink==1 and
             not (getattr(info,"st_file_attributes",0)&0x400),"EXACT_PRIVATE_RECEIPT")
        return path.read_bytes()
    need(status==0 and read("editor-finished",16)==b"PASS\n","OFFICIAL_INVOKETOOL")
    child=known.row(read("owner-exit.json",256))
    receipt=known.row(read("writer-receipt.json",1024))
    n=receipt.get("bytes")
    digest=hashlib.sha256(known.canonical(EXPECTED)+b"\n").hexdigest()
    need(child==dict(exit=0, forced=False) and type(n) is int and 0<n<=16384 and
         receipt==dict(status="PASS",attempts=1,bytes=n,request_bound=True,body_sha256=digest,
                       wrong_pin_empty=True,eof=True,read_completed=True),"COUNTED_NATIVE_SCOPE")
    need(known.capture(project)==before and ids==tuple(p.lstat().st_ino for p in
         (original_draft,original_mat,revision_record,result_new)) and known.checkout_unavailable(a.checkout_probe),
         "SAME_PROJECT_OBJECTS_AFTER_HOST")
    return dict(product_commit=BASE,package_sha256=a.pin,ordinary_sid=True,externally_verified=True,
                protected_checkout_denied=True,native_host_version="1.151.1",
                previous_registered_route_used=False,model_invoked=False,scope="ONE_SHOT_SYNTHETIC_LOCAL_HOST",
                host_fixture_grant=True,readonly_project_unchanged=True,request_bound=True,
                body_attempts=1,body_bytes=n,body_sha256=digest,wrong_pin_empty=True,
                direct_owner_exit=True,native_eof=True,read_completed=True)


def worker(a, here, phase):
    if os.environ.get("GITHUB_REF")!=BRANCH or os.environ.get("GITHUB_RUN_ATTEMPT")!="1":
        raise ValueError("CLOUD_ONLY_ONCE")
    return prepare(a,here,phase,candidate=BASE,
                  after_keep=lambda **kw: after_keep(accept_result=True,
                       on_dual=lambda **read_kw:run_host(here=here,**read_kw),**kw))

