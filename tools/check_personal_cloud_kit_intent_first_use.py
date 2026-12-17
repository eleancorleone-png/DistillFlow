"""Ordinary Windows same-kit optional intent first use; no plans or execution."""
from contextlib import ExitStack, redirect_stderr, redirect_stdout
import ctypes
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import traceback
from unittest.mock import patch

SOURCE_COMMIT = "3d8e1dba9a6acf8223941464a2e76a8d7e664898"
INNER_SHA = "bcd54a8ba276a2a75f1f4ee74ae5d4599ca9816eb0b497cefe20e3b190b0c09f"
PACKAGE = "distillflow-personal-cloud@0.19.0"
PROJECT = "fixture-prepared-intent-022"
SOURCE = b"def bump(n):\n    return n - 1\n"
TASK_A = "Keep the public sample output unchanged."
TASK_B = "Increase the public sample output by one."
HOLD = {"status":"HOLD","error":"EDIT_INTENT_PIN_UNAVAILABLE","authorized_dispatch":False}
ENV = {"SYSTEMROOT","WINDIR","SYSTEMDRIVE","TEMP","TMP","USERPROFILE","LOCALAPPDATA","PATH"}


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def sha(data):
    return sha256(data).hexdigest()


def wire(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",",":"),
                      allow_nan=False).encode("utf-8")


def exact(raw):
    def items(pairs):
        out={}
        for key,value in pairs:
            need(key not in out,"INTENT_FIRST_USE_DUPLICATED_JSON_KEY")
            out[key]=value
        return out
    return json.loads(raw,object_pairs_hook=items)


def snapshot(folder):
    return {p.relative_to(folder).as_posix():
            (sha(p.read_bytes()),p.stat().st_mtime_ns) if p.is_file() else None
            for p in folder.rglob("*")}


def invoke(launcher,cwd,verb,*args):
    need(verb in ("prepare","preview"),"INTENT_FIRST_USE_ACTION_OUT_OF_SCOPE")
    return subprocess.run([sys.executable,"-I","-B","-S",str(launcher),verb,*map(str,args)],
                          cwd=cwd,stdin=subprocess.DEVNULL,capture_output=True,check=False,timeout=25,
                          env={k:v for k,v in os.environ.items() if k.upper() in ENV})


def okay(result,status,tag):
    need(result.returncode==0 and not result.stderr and len(result.stdout.splitlines())==1
         and len(result.stdout)<4096,tag)
    body=exact(result.stdout)
    need(body["status"]==status,tag)
    return body


def denied(code, out, err):
    need(code==2 and not out and len(err.splitlines())==1 and 0<len(err)<256
         and wire(exact(err))==wire(HOLD),"INTENT_FIRST_USE_B_NOT_FIXED_HOLD")


def main(install,scratch,commit,archive):
    need(os.name=="nt" and not ctypes.windll.shell32.IsUserAnAdmin() and
         sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
         "INTENT_FIRST_USE_ORDINARY_WINDOWS_REQUIRED")
    need(commit==SOURCE_COMMIT and archive==INNER_SHA,"INTENT_FIRST_USE_FIXED_PRODUCT_PINS")
    need("PYTHONPATH" not in os.environ and "PYTHONHOME" not in os.environ and
         shutil.which("git") is None and not any((p/".git").exists()
         for p in (Path.cwd(),*Path.cwd().parents)),"INTENT_FIRST_USE_OUTSIDE_CHECKOUT_REQUIRED")
    stage,work=Path(install).resolve(strict=True),Path(scratch).resolve(strict=True)
    need(stage.name==PACKAGE and not stage.is_relative_to(work) and not work.is_relative_to(stage),
         "INTENT_FIRST_USE_KIT_ROOT_SCOPE")
    receipt=exact((stage/"bundle-manifest.json").read_bytes())
    provenance=(stage/"SOURCE-PROVENANCE.json").read_bytes()
    files=receipt["package"]["files"]
    need(receipt["sha256"]==INNER_SHA and receipt["status"]=="FILES_INSTALLED_NOT_EXECUTED"
         and receipt["workspace_relative_path"]==PACKAGE and
         exact(provenance)["candidate_commit"]==SOURCE_COMMIT and
         files["SOURCE-PROVENANCE.json"]==sha(provenance),"INTENT_FIRST_USE_INSTALL_RECEIPT_SCOPE")
    for member in ("preview/launch.py","distillflow/personal_prepare_cli.py","distillflow/edit_cli.py",
                   "distillflow/file_personal.py","distillflow/local_context.py",
                   "distillflow/edit_intent_preflight.py"):
        p=stage/member
        need(p.resolve(strict=True)==p and files[member]==sha(p.read_bytes()),
             "INTENT_FIRST_USE_REQUIRED_MEMBER_PIN")
    launcher=stage/"preview"/"launch.py"
    sys.path.insert(0,str(stage))
    try:
        from distillflow import edit_cli, file_personal, local_context
    finally:
        sys.path.pop(0)
    for module in (edit_cli,file_personal,local_context):
        leaf=module.__name__.rsplit(".",1)[1]+".py"
        need(Path(module.__file__).resolve(strict=True)==stage/"distillflow"/leaf,
             "INTENT_FIRST_USE_DIRECT_IMPORT_NOT_INSTALLED")

    old_stage=snapshot(stage)
    with TemporaryDirectory(prefix="kit-intent-first-use-",dir=work) as tmp:
        test=Path(tmp).resolve()
        source=test/"main.py"
        source.write_bytes(SOURCE)
        stamp=source.stat().st_mtime_ns
        claimed=test/"prepared"
        prepared=invoke(launcher,test,"prepare","--source",source,"--sha256",sha(SOURCE),
                         "--length",len(SOURCE),"--project",PROJECT,"--symbol","bump",
                         "--task",TASK_A,"--work",claimed,"--approve-local-snapshot",
                         "--retain-edit-intent-pin")
        issued=okay(prepared,"PREPARED","INTENT_FIRST_USE_NATIVE_PREPARE_FAILED")
        spec=claimed/"edit-spec.json"
        need(set(issued)=={"status","authorized_dispatch","spec","manifest_sha256","edit_intent_sha256"}
             and issued["authorized_dispatch"] is False and Path(issued["spec"])==spec,
             "INTENT_FIRST_USE_PREPARE_PIN_SCOPE")
        prepared_response=test/"trusted-prepare-response.json"
        prepared_response.write_bytes(prepared.stdout)
        retained=exact(prepared_response.read_bytes())
        catalog,intent=retained["manifest_sha256"],retained["edit_intent_sha256"]
        need(catalog!=intent and all(re.fullmatch(r"[a-f0-9]{64}",p) for p in (catalog,intent)),
             "INTENT_FIRST_USE_TWO_DISTINCT_PINS_MISSING")
        raw_spec=spec.read_bytes()
        document=exact(raw_spec)
        need(document["task"]==TASK_A and document["target"]=="main.py"
             and document["symbol"]=="bump" and document["required"]==[]
             and tuple(document["files"])==("main.py",),"INTENT_FIRST_USE_REAL_SPEC_SCOPE")
        independent=sha(wire({"domain":"DistillFlow.OfflineEditIntent/1","manifest_sha256":catalog,
                              "task_utf8_sha256":sha(TASK_A.encode("utf-8")),
                              "target":"main.py","symbol":"bump","required":[]}))
        need(independent==intent,"INTENT_FIRST_USE_INDEPENDENT_INTENT_MISMATCH")
        attempt=exact((claimed/"intake-attempt.json").read_bytes())
        old_item=document["files"]["main.py"]
        file_install=file_personal.FileInstallation(**attempt["installation"])
        native=file_personal.FilePersonal(file_install,project_id=PROJECT,principal_id="operator",
                                          mode=file_personal.FileMode.RECOVERY)
        record=native.reconcile(attempt["file_task_id"])
        catalog_entry=local_context.LocalEntry("main.py",local_context.LocalVersion.from_delivery(old_item))
        need(attempt["installation"]==document["installation"] and attempt["authorized_dispatch"] is False
             and record["status"]=="DELIVERED" and record["receipt"]["actual_sha256"]==sha(SOURCE)
             and record["receipt"]["actual_bytes"]==30 and record["receipt_sha256"]==old_item["receipt_sha256"]
             and local_context.manifest_sha256(file_install,(catalog_entry,))==catalog,
             "INTENT_FIRST_USE_NATIVE_RECEIPT_OR_CATALOG_MISMATCH")

        def preview_args(path,output):
            # Both values come from the successful preparation response, not
            # from the file selected for review or any newly calculated pin.
            return ("--spec",str(path),"--manifest-sha256",catalog,
                    "--expected-edit-intent-sha256",intent,"--out",str(output))

        stable=snapshot(claimed)
        a=test/"actual-a-preview.json"
        green=okay(invoke(launcher,test,"preview",*preview_args(spec,a)),
                   "PREVIEW","INTENT_FIRST_USE_MATCHED_PREVIEW_FAILED")
        a_raw=a.read_bytes()
        artifact=exact(a_raw)
        request=artifact["request_utf8"].encode("utf-8")
        view=exact(request)["messages"]
        marker=b"--- Task ---\n"
        content=view[0]["content"].encode("utf-8")
        need(len(view)==1 and view[0]["role"]=="user" and content.count(marker)==1 and
             content.split(marker,1)[1].split(b"\nEdit only the body",1)[0]==TASK_A.encode("utf-8") and
             TASK_B.encode("utf-8") not in content and
             green["artifact_sha256"]==sha(a_raw) and
             green["request_sha256"]==artifact["request_sha256"]==sha(request) and
             artifact["manifest_sha256"]==catalog and artifact["source_sha256"]==sha(SOURCE)
             and artifact["selection"]==[["main.py",0,30]],
             "INTENT_FIRST_USE_REQUEST_NOT_EXACT_A")
        changed=test/"public-b-spec-copy.json"
        a_literal=json.dumps(TASK_A).encode("ascii")
        need(raw_spec.count(a_literal)==1,"INTENT_FIRST_USE_TASK_FIXTURE_DUPLICATED")
        altered=raw_spec.replace(a_literal,json.dumps(TASK_B).encode("ascii"),1)
        changed.write_bytes(altered)
        b_record=exact(altered)
        need(list(b_record)==list(document) and tuple(b_record["files"])==tuple(document["files"])
             and b_record==dict(document,task=TASK_B) and changed.read_bytes()==altered,
             "INTENT_FIRST_USE_CONTROL_IS_NOT_TASK_ONLY")
        never=test/"must-not-exist.json"
        attempt_b=invoke(launcher,test,"preview",*preview_args(changed,never))
        denied(attempt_b.returncode,attempt_b.stdout,attempt_b.stderr)
        need(not never.exists(),"INTENT_FIRST_USE_B_CREATED_PREVIEW")

        # Independent targeted guard narrowly observes attempted calls inside
        # the installed child. The above product launch used native review.
        with ExitStack() as stack:
            spies=[]
            for obj,method in ((edit_cli,"FilePersonal"),(edit_cli.LocalContext,"open"),
                               (edit_cli,"CodeEdit"),(edit_cli,"DeepSeek"),(edit_cli,"check_task")):
                spies.append(stack.enter_context(patch.object(obj,method,
                                      side_effect=AssertionError("unexpected late operation"))))
            real=Path.open
            writes=[]
            def file_open(path,mode="r",*args,**kwargs):
                if any(ch in mode for ch in "xwa+"):
                    writes.append(path)
                    raise AssertionError("unexpected output write")
                return real(path,mode,*args,**kwargs)
            stack.enter_context(patch.object(Path,"open",new=file_open))
            stdout,stderr=io.StringIO(),io.StringIO()
            with redirect_stdout(stdout),redirect_stderr(stderr):
                status=edit_cli.main(["preview",*preview_args(changed,never)])
            denied(status,stdout.getvalue().encode(),stderr.getvalue().encode())
            need(not writes and all(spy.call_count==0 for spy in spies),"INTENT_FIRST_USE_LATE_CALLS")

        need(not never.exists() and a.read_bytes()==a_raw and spec.read_bytes()==raw_spec and
             changed.read_bytes()==altered and snapshot(claimed)==stable and snapshot(stage)==old_stage
             and source.read_bytes()==SOURCE and source.stat().st_mtime_ns==stamp and
             prepared_response.read_bytes()==prepared.stdout,"INTENT_FIRST_USE_CHANGED_STABLE_FIXTURE")
        return {"status":"INSTALLED_W14_OFFLINE_KIT_INTENT_FIRST_USE_PASS",
                "candidate_commit":SOURCE_COMMIT,"bundle_sha256":INNER_SHA,"package_label":PACKAGE,
                "first_use_scope":"same_ordinary_kit_install_before_cleanup",
                "source_sha256":sha(SOURCE),"native_file_receipt_sha256":record["receipt_sha256"],
                "manifest_sha256":catalog,"edit_intent_sha256":intent,
                "request_a_sha256":sha(request),"preview_a_sha256":sha(a_raw),
                "pins_retained_outside_selected_spec":True,"independent_intent_pin_verified":True,
                "task_only_copy_b_held":True,"no_written_b_preview":True,
                "observed_late_calls_in_installed_direct_preview":0,
                "original_source_spec_store_and_a_preview_unchanged":True,
                "launcher_verbs_exercised":["prepare","preview"],
                "system_process_telemetry":"not_measured","provider_dispatch":False,
                "formal_acceptance":False,"release":False,"owner_machine":"not_run"}


if __name__=="__main__":
    try:
        report=main(*sys.argv[1:])
    except Exception as exc:
        tag=exc.args[0] if type(exc) is RuntimeError and exc.args else None
        if not isinstance(tag,str) or not re.fullmatch(r"INTENT_FIRST_USE_[A-Z_0-9]{3,58}",tag):
            kinds={OSError:"OS",FileNotFoundError:"FILE",PermissionError:"PERMISSION",
                   TypeError:"TYPE",KeyError:"KEY",ValueError:"VALUE",subprocess.TimeoutExpired:"TIMEOUT"}
            at=next((f.lineno for f in reversed(traceback.extract_tb(exc.__traceback__))
                     if f.filename==__file__),0)
            tag=f"INTENT_FIRST_USE_WITNESS_{kinds.get(type(exc),'OTHER')}_LINE_{at}"
        print(json.dumps({"status":"HOLD","reason":tag,"release":False},sort_keys=True))
        raise SystemExit(2)
    print(json.dumps(report,sort_keys=True))
