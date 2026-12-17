"""Fixed Windows 0.18.0 product observation with a public FILE fixture."""
import ctypes
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import traceback
import re

COMMIT = "ae8fa1f5bcb623718e623f31e23ec93d4f8494ed"
BUNDLE = "17c51dfcb6bd76291864d230357ca716c9740480530730b39b668bac36f32999"
VERSION = "distillflow-personal-cloud@0.18.0"
PROJECT = "fixture-prepared-intent-022"
A = "Keep the public sample output unchanged."
B = "Increase the public sample output by one."
PRIMARY = b"def bump(n):\n    return n - 1\n"
RUNTIME = {"SYSTEMROOT","WINDIR","SYSTEMDRIVE","TEMP","TMP","USERPROFILE","LOCALAPPDATA"}


def need(ok, why):
    if not ok:
        raise RuntimeError(why)


def pin(b):
    return sha256(b).hexdigest()


def parse(raw):
    def unique(items):
        result = {}
        for k,v in items:
            need(k not in result, "BASELINE_INTENT_DUPLICATE_JSON_FIELD")
            result[k] = v
        return result
    return json.loads(raw, object_pairs_hook=unique)


def snapshot(path):
    return {p.relative_to(path).as_posix(): (p.read_bytes(),p.stat().st_mtime_ns) if p.is_file()
            else None for p in path.rglob("*")}


def positive(launch, work, verb, *args):
    need(verb in {"prepare","preview"}, "BASELINE_INTENT_SCOPE")
    ran = subprocess.run([sys.executable,"-I","-B","-S",str(launch),verb,*map(str,args)],
                         cwd=work, stdin=subprocess.DEVNULL,capture_output=True, check=False,
                         env={k:v for k,v in os.environ.items() if k.upper() in RUNTIME},timeout=25)
    need(ran.returncode == 0 and not ran.stderr and len(ran.stdout.splitlines()) == 1
         and len(ran.stdout) < 4096,
         "BASELINE_INTENT_PREPARE_FAILED" if verb == "prepare" else "BASELINE_INTENT_PREVIEW_FAILED")
    return parse(ran.stdout), ran.stdout


def main(installed, scratch, expected_commit, expected_archive):
    need(os.name == "nt" and not ctypes.windll.shell32.IsUserAnAdmin() and
         sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
         "BASELINE_INTENT_ORDINARY_WINDOWS_REQUIRED")
    need(expected_commit == COMMIT and expected_archive == BUNDLE,
         "BASELINE_INTENT_EXACT_018_PINS_REQUIRED")
    stage, scratch = Path(installed).resolve(strict=True),Path(scratch).resolve(strict=True)
    need(stage.name == VERSION and not scratch.is_relative_to(stage) and not any(
         (parent/".git").exists() for parent in (Path.cwd(),*Path.cwd().parents)),
         "BASELINE_INTENT_OUTSIDE_CHECKOUT_REQUIRED")
    record = parse((stage/"bundle-manifest.json").read_bytes())
    provenance = (stage/"SOURCE-PROVENANCE.json").read_bytes()
    files = record["package"]["files"]
    need(record["status"] == "FILES_INSTALLED_NOT_EXECUTED" and record["sha256"] == BUNDLE
         and record["workspace_relative_path"] == VERSION and
         parse(provenance)["candidate_commit"] == COMMIT and
         pin(provenance) == files["SOURCE-PROVENANCE.json"], "BASELINE_INTENT_INSTALL_PIN")
    for member in ("preview/launch.py","distillflow/personal_prepare_cli.py","distillflow/edit_cli.py",
                   "distillflow/file_personal.py","distillflow/local_context.py"):
        path = stage/member
        need(path.resolve(strict=True) == path and pin(path.read_bytes()) == files[member],
             "BASELINE_INTENT_SOURCE_PIN")
    launch = stage/"preview"/"launch.py"

    sys.path.insert(0,str(stage))
    try:
        from distillflow import file_personal, local_context
    finally:
        sys.path.pop(0)
    for module in (file_personal,local_context):
        leaf = module.__name__.rsplit(".",1)[1] + ".py"
        need(Path(module.__file__).resolve(strict=True) == stage/"distillflow"/leaf,
             "BASELINE_INTENT_NOT_INSTALLED_MODULE")

    install_before = snapshot(stage)
    with TemporaryDirectory(prefix="baseline-intent-022-",dir=scratch) as temp:
        root = Path(temp).resolve()
        need(not root.is_relative_to(stage) and not stage.is_relative_to(root),
             "BASELINE_INTENT_SCOPE_OVERLAP")
        source, work = root/"main.py", root/"prepared"
        source.write_bytes(PRIMARY)
        source_time = source.stat().st_mtime_ns
        prepared, prepared_output = positive(launch,root,"prepare",
            "--source",source,"--sha256",pin(PRIMARY),"--length",len(PRIMARY),
            "--project",PROJECT,"--symbol","bump","--task",A,"--work",work,
            "--approve-local-snapshot")
        spec = work/"edit-spec.json"
        need(prepared["status"] == "PREPARED" and prepared["authorized_dispatch"] is False
             and Path(prepared["spec"]) == spec, "BASELINE_INTENT_PREPARE_NOT_APPROVED")
        # Freeze the successful preparation response outside either submitted
        # spec: the later review never re-derives its expected pin from copy B.
        receipt = root/"trusted-original-prepare-response.json"
        receipt.write_bytes(prepared_output)
        manifest = parse(receipt.read_bytes())["manifest_sha256"]
        need(re.fullmatch(r"[a-f0-9]{64}",manifest), "BASELINE_INTENT_NO_RETAINED_MANIFEST")
        spec_bytes = spec.read_bytes()
        document = parse(spec_bytes)
        need(document["task"] == A and document["target"] == "main.py"
             and document["symbol"] == "bump" and document["required"] == []
             and set(document["files"]) == {"main.py"}, "BASELINE_INTENT_ORIGINAL_SPEC_SCOPE")
        marker = parse((work/"intake-attempt.json").read_bytes())
        installation = file_personal.FileInstallation(**marker["installation"])
        authoritative = file_personal.FilePersonal(installation, principal_id="operator",
                        project_id=PROJECT, mode=file_personal.FileMode.RECOVERY)
        delivery = authoritative.reconcile(marker["file_task_id"])
        item = document["files"]["main.py"]
        entry = local_context.LocalEntry("main.py",local_context.LocalVersion.from_delivery(item))
        need(marker["installation"] == document["installation"] and marker["authorized_dispatch"] is False
             and delivery["status"] == "DELIVERED" and delivery["expected_sha256"] == pin(PRIMARY)
             and delivery["expected_bytes"] == len(PRIMARY)
             and delivery["receipt"]["actual_sha256"] == pin(PRIMARY)
             and delivery["receipt"]["actual_bytes"] == len(PRIMARY)
             and delivery["receipt_sha256"] == item["receipt_sha256"]
             and local_context.manifest_sha256(installation,(entry,)) == manifest,
             "BASELINE_INTENT_NATIVE_FILE_OR_CATALOGUE_NOT_BOUND")
        intake_before = snapshot(work)

        def read_preview(location, intended, other, output):
            line, _ = positive(launch,root,"preview","--spec",location,
                               "--manifest-sha256",manifest,"--out",output)
            raw = output.read_bytes()
            artifact = parse(raw)
            request = artifact["request_utf8"].encode("utf-8")
            message = parse(request)["messages"]
            needle = ("--- Task ---\n" + intended + "\nEdit only the body of top-level function bump in main.py.").encode()
            need(len(message) == 1 and message[0]["role"] == "user" and
                 message[0]["content"].encode().count(needle) == 1 and
                 other.encode() not in message[0]["content"].encode() and
                 line["artifact_sha256"] == pin(raw) and
                 line["request_sha256"] == artifact["request_sha256"] == pin(request) and
                 line["status"] == artifact["status"] == "PREVIEW" and
                 artifact["source_sha256"] == pin(PRIMARY) and artifact["manifest_sha256"] == manifest and
                 artifact["target"] == "main.py" and artifact["symbol"] == "bump" and
                 artifact["selection"] == [["main.py",0,len(PRIMARY)]],
                 "BASELINE_INTENT_DID_NOT_OBSERVE_ACTUAL_REQUEST_TASK")
            return artifact, request, pin(raw)

        original, request_a, preview_a = read_preview(spec, A, B, root/"original-preview.json")
        altered = dict(document,task=B)
        path_b = root/"separate-public-fixture-spec.json"
        task_a_literal = json.dumps(A).encode("ascii")
        task_b_literal = json.dumps(B).encode("ascii")
        need(spec_bytes.count(task_a_literal) == 1, "BASELINE_INTENT_WRONG_TEST_SPEC_LITERAL")
        path_b.write_bytes(spec_bytes.replace(task_a_literal, task_b_literal, 1))
        actual_b = parse(path_b.read_bytes())
        need(list(actual_b) == list(document) and list(actual_b["files"]) == list(document["files"])
             and actual_b == altered and {k for k in document if actual_b[k] != document[k]} == {"task"},
             "BASELINE_INTENT_CONTROL_CHANGED_MORE_THAN_TASK")
        alternate, request_b, preview_b = read_preview(path_b, B, A, root/"alternate-preview.json")
        need(request_a.count(A.encode()) == 1 and request_a.replace(A.encode(),B.encode(),1)==request_b
             and pin(request_a) != pin(request_b) and preview_a != preview_b and
             {k for k in original if original[k] != alternate[k]} == {"request_utf8","request_sha256"},
             "BASELINE_INTENT_EXPECTED_TASK_ONLY_DELTA_MISSING")
        need(source.read_bytes() == PRIMARY and source.stat().st_mtime_ns == source_time
             and receipt.read_bytes() == prepared_output and spec.read_bytes() == spec_bytes and
             snapshot(work) == intake_before and snapshot(stage) == install_before,
             "BASELINE_INTENT_ORIGINAL_OR_NATIVE_STORE_MUTATED")
        return {"status":"INSTALLED_W06_EDIT_INTENT_BASELINE_CONFIRMED",
                "candidate_commit":COMMIT,"bundle_sha256":BUNDLE,"candidate_label":VERSION,
                "ordinary_windows_token":"VALIDATED_BY_OUTER_HARNESS",
                "native_old_catalog_pin_independent":True,"catalog_sha256":manifest,
                "native_file_receipt_sha256":delivery["receipt_sha256"],
                "original_prepare_response_sha256":pin(prepared_output),
                "source_sha256":pin(PRIMARY),
                "task_a_sha256":pin(A.encode()),"task_b_sha256":pin(B.encode()),
                "request_a_sha256":pin(request_a),"request_b_sha256":pin(request_b),
                "preview_a_sha256":preview_a,"preview_b_sha256":preview_b,
                "old_preview_b_status":"PREVIEW",
                "only_spec_task_and_rendered_task_bytes_changed":True,
                "original_spec_source_and_native_store_unchanged":True,
                "provider_dispatch":False,"formal_acceptance":False,"release":False}


if __name__=="__main__":
    try:
        row = main(*sys.argv[1:])
    except Exception as exc:
        tag = exc.args[0] if type(exc) is RuntimeError and exc.args else None
        if not isinstance(tag,str) or not re.fullmatch(r"BASELINE_INTENT_[A-Z_0-9]{3,58}",tag):
            names = {OSError:"OS",FileNotFoundError:"FILE",PermissionError:"PERMISSION",
                     TypeError:"TYPE",ValueError:"VALUE",KeyError:"KEY",subprocess.TimeoutExpired:"TIMEOUT"}
            line = next((f.lineno for f in reversed(traceback.extract_tb(exc.__traceback__))
                         if f.filename==__file__),0)
            tag = f"BASELINE_INTENT_WITNESS_{names.get(type(exc),'OTHER')}_LINE_{line}"
        print(json.dumps({"status":"HOLD","reason":tag,"release":False},sort_keys=True))
        raise SystemExit(2)
    print(json.dumps(row,sort_keys=True))
