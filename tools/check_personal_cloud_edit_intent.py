"""Same-operator Windows old/new installed intent gate, public fixtures only."""
from contextlib import ExitStack, redirect_stderr, redirect_stdout
import ctypes
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import traceback
from unittest.mock import patch

OLD_COMMIT = "1ab554a65ecdcaccf7cabbeba8e517db70160df2"
OLD_BUNDLE = "9b5b0ee8e1cc7cba914e5c8edcf87f84569b59019f9652fcde386cf4f9f1517d"
OLD_LABEL, NEW_LABEL = "distillflow-personal-cloud@0.17.0", "distillflow-personal-cloud@0.24.0"
PROJECT = "fixture-intent-021"
PRIMARY = b"def bump(n):\n    return n - 1\n"
DEP = b"# Public neutral fixture context.\n"
TARGET, HELPER = "main.py", "helper.py"
RUNTIME = {"SYSTEMROOT","WINDIR","SYSTEMDRIVE","TEMP","TMP","USERPROFILE","LOCALAPPDATA"}
METADATA = {"status":"CLARIFICATION_REQUIRED","authorized_dispatch":False,
            "action":"REVIEW_MARKED_BYTES_AND_PREPARE_AGAIN","offset_basis":"UTF8_ZERO_BASED_HALF_OPEN"}


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def pin(raw):
    return sha256(raw).hexdigest()


def wire(record):
    return json.dumps(record, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("ascii")


def snap(path):
    return {p.relative_to(path).as_posix():
            (p.read_bytes(), p.stat().st_mtime_ns) if p.is_file() else None for p in path.rglob("*")}


def wrong(digest):
    return ("0" if digest[0] != "0" else "1") + digest[1:]


def launch(launcher, context, *args):
    need(args[0] in {"prepare", "preview"}, "INTENT_TEST_SELECTED_UNAPPROVED_ACTION")
    run = subprocess.run([sys.executable,"-I","-B","-S",str(launcher),*map(str,args)],
                         cwd=context, stdin=subprocess.DEVNULL, capture_output=True,
                         timeout=20, check=False,
                         env={k:v for k,v in os.environ.items() if k.upper() in RUNTIME})
    return run.returncode, run.stdout, run.stderr


def decode(body):
    def unique(pairs):
        value = {}
        for k,v in pairs:
            need(k not in value, "INTENT_DUPLICATE_RESULT_KEY")
            value[k] = v
        return value
    return json.loads(body, object_pairs_hook=unique)


def expect(result, wanted, code, category):
    rc, out, err = result
    need(rc == code and not err and len(out.splitlines()) == 1 and len(out) <= 2048, category)
    report = decode(out)
    need(report["status"] == wanted, category)
    return report


def clarify(result, spans, *, truncated=False):
    data = expect(result, "CLARIFICATION_REQUIRED", 2, "INTENT_EXPECTED_ONE_CLARIFICATION_LINE")
    expected = dict(METADATA, ranges=spans, truncated=truncated)
    need(wire(data) == wire(expected), "INTENT_CLARIFICATION_OFFSETS_OR_REDACTION")
    return data


def no_clarification(result):
    rc, out, err = result
    need(rc == 2 and b"CLARIFICATION_REQUIRED" not in (out + err),
         "INTENT_PRECONDITION_EXPOSED_CLARIFICATION")


def install(path, label, commit, archive, members):
    stage = Path(path).resolve(strict=True)
    rec = decode((stage / "bundle-manifest.json").read_bytes())
    p = (stage / "SOURCE-PROVENANCE.json").read_bytes()
    file_pins = rec["package"]["files"]
    need(stage.name == label and rec["workspace_relative_path"] == label and
         rec["status"] == "FILES_INSTALLED_NOT_EXECUTED" and rec["sha256"] == archive
         and decode(p)["candidate_commit"] == commit and pin(p) == file_pins["SOURCE-PROVENANCE.json"],
         "INTENT_INSTALL_NOT_PINNED")
    for source in (*members,"preview/launch.py"):
        member = stage / source
        need(member.resolve(strict=True) == member and pin(member.read_bytes()) == file_pins[source],
             "INTENT_INSTALLED_SOURCE_MISMATCH")
    return stage


def expected_case(lines, indexes, separator="\r\n"):
    """Expected locations from declared original fixture parts, not product IR."""
    ranges, cursor = [], 0
    for i, (prefix,value) in enumerate(lines):
        n, m = len(prefix.encode("utf-8")), len(value.encode("utf-8"))
        if i in indexes:
            ranges.append([cursor+n,cursor+n+m])
        cursor += n+m+len(separator.encode("ascii"))
    return separator.join(p+v for p,v in lines),ranges[:8],len(ranges)>8


def verify_only_read_lineage(root, new, old):
    sys.path.insert(0,str(new))
    try:
        from distillflow import edit_cli, edit_intent_preflight, file_personal, personal_prepare_cli as prep
    finally:
        sys.path.pop(0)
    for module in (edit_cli, edit_intent_preflight, file_personal, prep):
        name = module.__name__.rsplit(".",1)[1]
        need(Path(module.__file__).resolve(strict=True) == new/"distillflow"/(name+".py"),
             "INTENT_COLD_SENTINEL_NOT_INSTALLED")
    nl, ol = new/"preview"/"launch.py", old/"preview"/"launch.py"
    data = root/"fixture-originals"
    data.mkdir()
    primary, helper = data/TARGET, data/HELPER
    primary.write_bytes(PRIMARY)
    helper.write_bytes(DEP)
    original = snap(data)
    all_before = snap(new), snap(old)

    def prep_args(task, work, pair=True, approved=True):
        main = ("--source",str(primary),"--sha256",pin(PRIMARY),"--length",str(len(PRIMARY)),
                "--project",PROJECT,"--symbol","bump","--task",task,"--work",str(work))
        extra = ("--dependency",str(helper),"--dependency-sha256",pin(DEP),
                 "--dependency-length",str(len(DEP)),"--approve-local-dependency")
        return main + (("--approve-local-snapshot",) if approved else ()) + (extra if pair else ())

    def prepared(launcher, name, task, pair):
        work = root/name
        argv = prep_args(task, work, pair=pair)
        ready = expect(launch(launcher,root,"prepare",*argv), "PREPARED",0,"INTENT_FIXTURE_PREPARE_FAILED")
        spec = work/"edit-spec.json"
        manifest = ready["manifest_sha256"]
        doc = decode(spec.read_bytes())
        need(Path(ready["spec"]) == spec and ready["authorized_dispatch"] is False
             and re.fullmatch(r"[a-f0-9]{64}",manifest) and doc["task"].encode() == task.encode()
             and doc["target"] == TARGET and doc["symbol"] == "bump"
             and doc["required"] == ([HELPER] if pair else []),
             "INTENT_FIXTURE_SPEC_NOT_BYTE_PRESERVING")
        return spec, manifest

    def preview_args(spec,pin_value,out):
        return ("--spec",str(spec),"--manifest-sha256",pin_value,"--out",str(out))

    def rendered(launcher,spec,manifest,out,task):
        parsed = expect(launch(launcher,root,"preview",*preview_args(spec,manifest,out)),
                        "PREVIEW",0,"INTENT_FIXTURE_PREVIEW_FAILED")
        raw = out.read_bytes()
        doc = decode(raw)
        request = doc["request_utf8"].encode()
        prompt = decode(request)["messages"][0]["content"].encode()
        premise = b"--- Task ---\n"+task.encode()+b"\nEdit only the body of top-level function bump in main.py."
        need(parsed["artifact_sha256"] == pin(raw) and parsed["request_sha256"] ==
             doc["request_sha256"] == pin(request) and doc["manifest_sha256"] == manifest and
             doc["source_sha256"] == pin(PRIMARY) and prompt.count(premise) == 1,
             "INTENT_TASK_PASS_THROUGH_OR_REQUEST_PIN_CHANGED")
        return raw

    def direct(func,argv):
        a,b = io.StringIO(),io.StringIO()
        with redirect_stdout(a),redirect_stderr(b):
            try:
                status=func(list(argv))
            except SystemExit as exc:
                status=exc.code
        return status,a.getvalue().encode(),b.getvalue().encode()

    conflict, first_offsets, trunc = expected_case([
        ("Goal: ","把测试保留"),("Conflict: ","允许还是拒绝?"),
        ("Requirement: ","保留原文")],{1})
    spec, manifest = prepared(ol,"old-conflicted-catalogue",conflict,True)
    prior_body = spec.read_bytes()
    initial = decode(prior_body)
    receipts, ids = {},set()
    for name, marker, original_bytes in ((TARGET,"intake-attempt.json",PRIMARY),
                                         (HELPER,"dependency-attempt.json",DEP)):
        note = decode((spec.parent/marker).read_bytes())
        store = file_personal.FileInstallation(**note["installation"])
        file_reader = file_personal.FilePersonal(store, project_id=PROJECT, principal_id="operator",
                                                 mode=file_personal.FileMode.RECOVERY)
        info = file_reader.reconcile(note["file_task_id"])
        ids.add(note["file_task_id"])
        receipts[name] = info["receipt_sha256"]
        need(note["installation"] == initial["installation"] and
             info["status"] == "DELIVERED" and info["receipt"]["actual_sha256"] == pin(original_bytes) and
             info["receipt"]["actual_bytes"] == len(original_bytes) and
             info["receipt_sha256"] == initial["files"][name]["receipt_sha256"],
             "INTENT_OLD_NATIVE_RECEIPT_NOT_AUTHENTIC")
    need(len(ids)==2 and len(set(receipts.values()))==2,
         "INTENT_OLD_REVIEW_NOT_TWO_SEPARATE_FILE_TASKS")
    old_preview = root/"occupied-preview.json"
    old_raw = rendered(ol,spec,manifest,old_preview,conflict)
    work, refused_out = root/"new-prepare-conflict", root/"no-preview.json"
    retained = snap(spec.parent)
    prepare_argv = prep_args(conflict,work)
    clarify(launch(nl,root,"prepare",*prepare_argv),first_offsets,truncated=trunc)
    clarify(launch(nl,root,"preview",*preview_args(spec,manifest,refused_out)),first_offsets,truncated=trunc)
    occupied = launch(nl,root,"preview",*preview_args(spec,manifest,old_preview))
    need(occupied[0] == 2 and old_preview.read_bytes() == old_raw and not work.exists() and
         not refused_out.exists() and snap(spec.parent)==retained and spec.read_bytes()==prior_body,
         "INTENT_PAIR_SIDE_EFFECT_OR_NATIVE_FIXTURE_CHANGED")

    def guard_preview(path, manifest_arg, out, *, expected=None, call_intent=0):
        before = snap(spec.parent)
        with ExitStack() as stack:
            denied = []
            for obj,name in ((edit_cli,"FilePersonal"),(edit_cli.LocalContext,"open"),(edit_cli,"CodeEdit"),
                             (edit_cli,"DeepSeek")):
                denied.append(stack.enter_context(patch.object(obj,name,
                              side_effect=AssertionError("unexpected downstream edit operation"))))
            real_open = Path.open
            writes = []
            def watched_open(local, mode="r", *a, **kw):
                if any(flag in mode for flag in "xwa+"):
                    writes.append(local)
                    raise AssertionError("unexpected file output")
                return real_open(local,mode,*a,**kw)
            stack.enter_context(patch.object(Path,"open",new=watched_open))
            caught = stack.enter_context(patch.object(edit_cli,"check_task",wraps=edit_cli.check_task))
            report=direct(edit_cli.main,("preview",*preview_args(path,manifest_arg,out)))
            if expected is None:
                no_clarification(report)
            else:
                clarify(report,expected[0],truncated=expected[1])
            need(caught.call_count == call_intent and all(spy.call_count==0 for spy in denied)
                 and not writes,"INTENT_PREVIEW_DOWNSTREAM_OR_PRECONDITION_ORDER")
        need(snap(spec.parent)==before and not out.exists(),"INTENT_PREVIEW_GUARD_CHANGED_FILES")

    with ExitStack() as stack:
        called = stack.enter_context(patch.object(prep,"check_task",wraps=prep.check_task))
        forbidden = [stack.enter_context(patch.object(obj, name, side_effect=AssertionError("late prep operation")))
                     for obj,name in ((prep,"_engine"),(prep.FilePersonal,"initialize"),
                                      (prep.FilePersonal,"approve_new"),(prep.FilePersonal,"deliver"),
                                      (prep,"_save_new"),(prep,"_publish_spec"),(Path,"mkdir"))]
        clarify(direct(prep.main,prepare_argv),first_offsets,truncated=trunc)
        need(called.call_count==1 and all(spy.call_count==0 for spy in forbidden),
             "INTENT_PREPARE_LATE_EFFECT_ENTRYPOINT")
        no_clarification(direct(prep.main,prep_args(conflict,work,approved=False)))
        need(called.call_count==1 and all(spy.call_count==0 for spy in forbidden),
             "INTENT_PREPARE_CHECKED_BEFORE_APPROVAL")

    guard_preview(spec,manifest,refused_out,expected=(first_offsets,trunc),call_intent=1)
    guard_preview(spec,wrong(manifest),refused_out)
    no_clarification(launch(nl,root,"preview",*preview_args(spec,wrong(manifest),refused_out)))
    bad=root/"bad-spec.json"
    bad.write_bytes(wire(dict(initial, unexpected_field="public-fixture")))
    guard_preview(bad,manifest,refused_out)
    no_clarification(launch(nl,root,"preview",*preview_args(bad,manifest,refused_out)))
    foreign = root/"bad-required-scope.json"
    foreign.write_bytes(wire(dict(initial,required=["not-in-fixed-catalogue.py"])))
    guard_preview(foreign,manifest,refused_out)
    no_clarification(launch(nl,root,"preview",*preview_args(foreign,manifest,refused_out)))
    no_clarification(launch(nl,root,"prepare",*prep_args(conflict,work,approved=False)))
    no_clarification(launch(nl,root,"preview",*preview_args(spec,manifest,refused_out),"--spec",spec))
    need(not work.exists() and not refused_out.exists(),
         "INTENT_PRECONDITION_REFUSAL_CREATED_OUTPUT")

    cases = {
        "ambiguous_utf8_crlf":expected_case([("Goal: ","雪"),("Ambiguity: ","范围？")],{1}),
        "literal_reversed_repeated":expected_case([("Goal: ","明确"),("Requirement: ","Do not 保存"),
              ("Requirement: ","Do 保存"),("Requirement: ","Do not 保存"),
              ("Requirement: ","Do 保存")],{1,2,3,4},"\n"),
        "truncated_nine_issues":expected_case([("Goal: ","边界")]+[
              ("Conflict: ",f"分歧 {i}") for i in range(9)],set(range(1,10)),"\n"),
    }
    for idx,(name,(task,locations,limited)) in enumerate(cases.items()):
        # Scope: operator-authored alternate spec reuses same exact actual native
        # catalogue. Catalogue digest does not authenticate this new task.
        alternate = root/f"valid-variant-{idx}.json"
        alternate.write_bytes(wire(dict(initial,task=task)))
        candidate_work = root/f"should-not-create-{idx}"
        clarify(launch(nl,root,"prepare",*prep_args(task,candidate_work)),locations,truncated=limited)
        clarify(launch(nl,root,"preview",*preview_args(alternate,manifest,refused_out)),
                locations,truncated=limited)
        need(not candidate_work.exists() and not refused_out.exists(),
             "INTENT_VARIANT_PREVIEW_OR_WORK_CREATED")

    positive = [
        ("plain_chinese", "  保留原文，不替我决定。 \r\n请先检查函数。  ",False),
        ("clear_structured_pair","Goal: 保留原字节\r\nRequirement: Do 保留\r\nSuggestion: 可检查",True),
        ("mixed_unknown_opaque","Goal: 直接处理\r\nOther: 不识别\r\nConflict: 按原样",True),
        ("bom_preserved_opaque","\ufeffGoal: 中文保留\nConflict: 这条保持不透明",False),
    ]
    stable_samples={}
    for label, task, pair in positive:
        p, m = prepared(ol,"old-"+label,task,pair)
        stable = snap(p.parent)
        a=rendered(ol,p,m,root/(label+"-old.json"),task)
        b=rendered(nl,p,m,root/(label+"-new.json"),task)
        need(a==b and snap(p.parent)==stable,"INTENT_SAFE_TASK_BYTE_COMPATIBILITY_REGRESSION")
        stable_samples[label]=pin(a)
    fresh,m=prepared(nl,"new-corrected-distinct","Goal: 保留证据\nRequirement: Do 保留",True)
    rendered(nl,fresh,m,root/"corrected-preview.json","Goal: 保留证据\nRequirement: Do 保留")
    need(snap(data)==original and snap(spec.parent)==retained and (snap(new), snap(old))==all_before,
         "INTENT_FIXTURE_OLD_SPEC_INSTALL_ORIGINALS_UNCHANGED")
    return {"baseline_installed_conflict_prepare_and_preview":"PASSED_BEFORE_CORRECTION",
            "native_file_receipt_sha256":receipts,"fixed_old_catalogue_preview_pin":manifest,
            "old_preview_remained_byte_identical":True,"new_prepare_folder_absent":True,
            "new_preview_neither_created_nor_overwritten":True,
            "effect_boundary_calls_for_clarification":0,
            "precondition_denials_before_clarification":True,
            "multi_byte_and_overflow_cases":list(cases),
            "unchanged_compatible_preview_sha256":stable_samples,
            "new_corrected_flow_prepares_and_previews":True}


def main(new,old,scratch,commit,bundle):
    need(os.name=="nt" and not ctypes.windll.shell32.IsUserAnAdmin() and
         sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
         "INTENT_ORDINARY_WINDOWS_REQUIRED")
    need(re.fullmatch(r"[a-f0-9]{40}",commit) and re.fullmatch(r"[a-f0-9]{64}",bundle),
         "INTENT_FIXED_PRODUCT_PINS_REQUIRED")
    stable = ("distillflow/edit_cli.py","distillflow/personal_prepare_cli.py","distillflow/file_personal.py")
    new = install(new,NEW_LABEL,commit,bundle,(*stable,"distillflow/edit_intent_preflight.py"))
    old = install(old,OLD_LABEL,OLD_COMMIT,OLD_BUNDLE,stable)
    scratch = Path(scratch).resolve(strict=True)
    need(new != old and not scratch.is_relative_to(old) and not scratch.is_relative_to(new) and
         not any((p/".git").exists() for p in (Path.cwd(),*Path.cwd().parents)),
         "INTENT_PRIVATE_TEST_OUTSIDE_CHECKOUT_REQUIRED")
    with TemporaryDirectory(prefix="intent-021-",dir=scratch) as temp:
        root = Path(temp).resolve()
        data = verify_only_read_lineage(root,new,old)
    return {"status":"INSTALLED_W06_EDIT_INTENT_CLARIFICATION_PASS",
            "candidate_commit":commit,"bundle_sha256":bundle,"historical_commit":OLD_COMMIT,
            "historical_bundle_sha256":OLD_BUNDLE,"ordinary_identity":"OUTER_HARNESS",
            "shared_old_native_spec":True,"scope":"PUBLIC_SYNTHETIC_WINDOWS_ONLY",
            "provider_dispatch":False,"owner_machine":"not_run","formal_acceptance":False,
            "release":False,**data}


if __name__=="__main__":
    try:
        report=main(*sys.argv[1:])
    except Exception as exc:
        reason=exc.args[0] if type(exc) is RuntimeError and exc.args else None
        if not isinstance(reason,str) or not re.fullmatch(r"INTENT_[A-Z_0-9]{4,70}",reason):
            kind={OSError:"OS",FileNotFoundError:"FILE",PermissionError:"PERMISSION",TypeError:"TYPE",
                  ValueError:"VALUE",KeyError:"KEY",subprocess.TimeoutExpired:"TIMEOUT"}.get(type(exc),"OTHER")
            line=next((frame.lineno for frame in reversed(traceback.extract_tb(exc.__traceback__))
                       if frame.filename==__file__),0)
            reason=f"INTENT_WITNESS_{kind}_LINE_{line}"
        print(json.dumps({"status":"HOLD","reason":reason,"release":False},sort_keys=True))
        raise SystemExit(2)
    print(json.dumps(report,sort_keys=True))
