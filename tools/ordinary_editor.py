"""Bounded helper *inside* the already-confined ordinary hosted witness."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

COMMIT = "5333c1dd678257d8b3d71cbd683e0923ad2d3d0d"
BRANCH = "refs/heads/work/w09-editor-custody-full-ref-once"
NAMES = {"package.json","extension.cjs","test.cjs"}
SETTINGS = {"telemetry.telemetryLevel":"off","update.mode":"none",
            "extensions.autoUpdate":False,"workbench.startupEditor":"none"}

def check(ok):
    if not ok:
        raise ValueError("DF_ORDINARY_EDITOR_HOLD")

def dir_(path):
    st = path.lstat()
    check(path.resolve(strict=True) == path and stat.S_ISDIR(st.st_mode)
          and not getattr(st, "st_file_attributes", 0) & 0x400)
    return path

def file_(path, limit, pin=None):
    before = path.lstat()
    check(path.resolve(strict=True) == path and stat.S_ISREG(before.st_mode)
          and not getattr(before, "st_file_attributes", 0) & 0x400 and before.st_nlink == 1
          and 0 < before.st_size <= limit)
    with path.open("rb") as stream:
        check(os.path.samestat(before,os.fstat(stream.fileno())))
        data=stream.read(limit+1)
    check(os.path.samestat(before,path.lstat()) and len(data)==before.st_size
          and (pin is None or hashlib.sha256(data).hexdigest()==pin))
    return data

def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode("ascii")+b"\n"

def write_new(path, data):
    with path.open("xb") as out:
        check(out.write(data)==len(data))

def run_editor(*, stage, assets, editor_pin, extension_pins, bridge_pin,
               expected_sid, verify_effective_sid):
    # Call only from the inherited private_job supervised ordinary child in the
    # fenced scratch workflow. The outer supervisor owns tree/ACL/profile cleanup.
    check(os.name=="nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
          and os.environ.get("GITHUB_ACTIONS")=="true"
          and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted"
          and os.environ.get("GITHUB_REPOSITORY")=="eleancorleone-png/DistillFlow"
          and os.environ.get("GITHUB_REF")==BRANCH and os.environ.get("GITHUB_RUN_ATTEMPT")=="1")
    check(re.fullmatch(r"S-1-5-21(?:-\d+){4}", expected_sid)
          and ctypes.windll.shell32.IsUserAnAdmin()==0)
    verify_effective_sid(expected_sid, ordinary=True)
    stages={dir_(Path(stage)),dir_(Path(assets))}
    stage,assets=Path(stage),Path(assets)
    check(len(stages)==2 and re.fullmatch(r"df-w09-editor-[a-f0-9]{32}",stage.name))
    caller=dir_(stage/"caller")
    code=assets/"Code.exe"
    ext=dir_(assets/"vscode_editor_witness")
    check(set(extension_pins)==NAMES and {p.name for p in ext.iterdir()}==NAMES)
    for pin in [editor_pin,bridge_pin,*extension_pins.values()]:
        check(type(pin) is str and re.fullmatch(r"[a-f0-9]{64}",pin))
    # Outer runner must pin and stage the entire ZIP/dependency tree read-only.
    # The leaf checks below are additional and cannot replace that admission.
    file_(code,300_000_000,editor_pin)
    check(json.loads(file_(assets/"5333c1dd67"/"resources"/"app"/"product.json",2_000_000))
          .get("commit")==COMMIT)
    for name,pin in extension_pins.items():
        file_(ext/name,131_072,pin)
    file_(caller/"installed_read_launcher.py",131_072,bridge_pin)
    names=("writer-first.json","writer-prewrite.json","writer-terminal.json","writer-hold.json","editor-finished","owner-process-exit.json","private-counted-pair.json")
    check(not any((caller/n).exists() or (caller/n).is_symlink() for n in names))
    profile,extensions=stage/"editor-profile",stage/"editor-extensions"
    for path in (profile,extensions):
        path.mkdir(exist_ok=False)
        dir_(path)
    user=profile/"User"
    user.mkdir(exist_ok=False)
    write_new(user/"settings.json",canonical(SETTINGS))
    env={k:os.environ[k] for k in ("SystemRoot","WINDIR","SystemDrive","GITHUB_ACTIONS",
        "RUNNER_ENVIRONMENT","GITHUB_REPOSITORY","GITHUB_EVENT_NAME","GITHUB_REF",
        "GITHUB_SHA","GITHUB_RUN_ATTEMPT") if k in os.environ}
    for key in ("TEMP","TMP","APPDATA","LOCALAPPDATA","USERPROFILE"):
        path=Path(os.environ[key])
        dir_(path)
        env[key]=str(path)  # caller already provisions ephemeral ordinary profile paths
    env["PATH"]=str(Path(env["SystemRoot"])/"System32")
    env["DF_EDITOR_FIXTURE"]=str(caller)
    env["DF_EDITOR_PYTHON"]=sys.executable
    argv=[str(code),"--new-window","--skip-welcome","--skip-release-notes",
          f"--user-data-dir={profile}",f"--extensions-dir={extensions}",
          f"--extensionDevelopmentPath={ext}",f"--extensionTestsPath={ext/'test.cjs'}"]
    with subprocess.Popen(argv,env=env,cwd=caller,shell=False,close_fds=True,
                          stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL) as process:
        try:
            check(process.wait(timeout=120)==0)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=5)
    check(file_(caller/"editor-finished",16)==b"PASS\n"
          and not (caller/"writer-hold.json").exists()
          and not (caller/"writer-hold.json").is_symlink())
    first_raw=file_(caller/"writer-first.json",256)
    count=json.loads(first_raw).get("native_count")
    check(type(count) is int and 0 < count <= 16384
          and first_raw==canonical(dict(attempts=1,frame_bytes=count,native_count=count)))
    check(file_(caller/"writer-prewrite.json",256)==canonical(dict(boundary="ENCODED_BEFORE_WRITE",
                                                                  second_attempts=0)))
    terminal=file_(caller/"writer-terminal.json",256)
    row=json.loads(terminal)
    eof,control=row.get("native_eof"),row.get("stopped_on")
    check(eof in ("HANDLE_EOF","BROKEN_PIPE","PIPE_NOT_CONNECTED")
          and control in ("EOF","EXACT_CANCEL")
          and terminal==canonical(dict(status="STOPPED_WITH_NATIVE_EOF",native_eof=eof,
                stopped_on=control,attempts=1,second_attempts=0,replay=False)))
    check(file_(caller/"joint-scope.json",256)==canonical(dict(installed_product=True,
        scripted_consent=True,native_consent=False,reader_drained=True,wrong_binding_refused=True,ui_pending=False)))
    check(file_(caller/"owner-process-exit.json",256)==canonical(dict(
        source="DIRECT_CHILD_HANDLE", exit_code=0, forced_cleanup=False)))
    pair=json.loads(file_(caller/"private-counted-pair.json",66000))
    check(type(pair) is dict and pair.keys()=={"request","response","native_bytes"})
    request,response=bytes.fromhex(pair["request"]),bytes.fromhex(pair["response"])
    check(request.endswith(b"\n") and response.endswith(b"\n") and
          request.count(b"\n")==response.count(b"\n")==1 and len(request)<=16385 and
          len(response)==count==pair["native_bytes"])
    req,reply=json.loads(request),json.loads(response)
    check(type(req["id"]) is type(reply["id"]) and req["id"]==reply["id"] and
          req["method"]=="tools/call" and req["params"]["name"]=="local_confirmed_intent_preview"
          and req["params"].get("arguments") in ({},None) and reply["result"]["isError"] is False)
    return "EDITOR_SIGNALS_VERIFIED_PENDING_OUTER_CLEANUP"
