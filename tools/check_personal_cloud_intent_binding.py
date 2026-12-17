"""Independent native Windows green ready-check for optional edit intent pin."""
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

OLD_COMMIT = "ae8fa1f5bcb623718e623f31e23ec93d4f8494ed"
OLD_ARCHIVE = "17c51dfcb6bd76291864d230357ca716c9740480530730b39b668bac36f32999"
OLD_LABEL = "distillflow-personal-cloud@0.18.0"
NEW_LABEL = "distillflow-personal-cloud@0.26.0"
TARGET, HELPER, PROJECT = "main.py","helper.py","fixture-edit-binding-022"
MAIN, DEP = b"def bump(n):\n    return n - 1\n", b"# Fixed public context only.\n"
A = "Goal: 保留原文\r\nRequirement: Do 保留\r\nSuggestion: 检查"
B = "Goal: 检查另外的示例\r\nRequirement: Do 检查\r\nSuggestion: 保留"
SINGLE = "\ufeff  按原样保留，先检查函数。\r\n"
CONFLICT = "Goal: 先核对意图\r\nConflict: 是否替换？"
FLAG, EXPECT = "--retain-edit-intent-pin","--expected-edit-intent-sha256"
HOLD = {"status":"HOLD","error":"EDIT_INTENT_PIN_UNAVAILABLE","authorized_dispatch":False}
RUNTIME = {"SYSTEMROOT","WINDIR","SYSTEMDRIVE","TEMP","TMP","USERPROFILE","LOCALAPPDATA"}


def need(ok, tag):
    if not ok:
        raise RuntimeError(tag)


def pin(raw):
    return sha256(raw).hexdigest()


def wire(value, ascii_only=False):
    return json.dumps(value, sort_keys=True, separators=(",",":"), ensure_ascii=ascii_only,
                      allow_nan=False).encode("utf-8")


def exact(raw):
    def unique(items):
        out={}
        for k,v in items:
            need(k not in out,"BOUND_INTENT_DUPLICATE_JSON_KEY")
            out[k] = v
        return out
    return json.loads(raw,object_pairs_hook=unique)


def wrong(digest):
    return ("0" if digest[0] != "0" else "1") + digest[1:]


def snapshot(path):
    return {p.relative_to(path).as_posix():(pin(p.read_bytes()),p.stat().st_mtime_ns) if p.is_file()
            else None for p in path.rglob("*")}


def retained_pin(document, manifest):
    return pin(wire({"domain":"DistillFlow.OfflineEditIntent/1","manifest_sha256":manifest,
                     "task_utf8_sha256":pin(document["task"].encode("utf-8","strict")),
                     "target":document["target"],"symbol":document["symbol"],
                     "required":document["required"]}))


def response(result, wanted, rc, why):
    status, out, err = result
    need(status==rc and not err and len(out.splitlines())==1 and len(out)<4096,why)
    data=exact(out)
    need(data["status"]==wanted,why)
    return data


def deny(result):
    rc, out, err = result
    need(rc==2 and not out and len(err.splitlines())==1 and 0<len(err)<256 and
         wire(exact(err))==wire(HOLD),"BOUND_INTENT_NOT_REDACTED_HOLD")


def direct(method, args):
    out,err=io.StringIO(),io.StringIO()
    with redirect_stdout(out),redirect_stderr(err):
        try:
            rc=method(list(args))
        except SystemExit as exc:
            rc=exc.code
    return rc,out.getvalue().encode("utf-8"),err.getvalue().encode("utf-8")


def invoke(launch, cwd, verb, *args):
    # In addition to the two offline verbs, admit exactly the four
    # misplaced-option controls with this fixed public placeholder.
    misplaced = {(option, "PUBLIC_TEST_INPUT", command)
                 for option, command in ((EXPECT, "preview"), (FLAG, "prepare"))}
    misplaced |= {(option + "=PUBLIC_TEST_INPUT", command)
                  for option, command in ((EXPECT, "preview"), (FLAG, "prepare"))}
    need(verb in ("prepare","preview") or (verb,*args) in misplaced,
         "BOUND_INTENT_TEST_ROUTE_OUT_OF_SCOPE")
    call=subprocess.run([sys.executable,"-I","-B","-S",str(launch),verb,*map(str,args)],
                        cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True,check=False,timeout=25,
                        env={k:v for k,v in os.environ.items() if k.upper() in RUNTIME})
    return call.returncode,call.stdout,call.stderr


def installed(folder,label,commit,sha,members):
    folder=Path(folder).resolve(strict=True)
    receipt=exact((folder/"bundle-manifest.json").read_bytes())
    provenance=(folder/"SOURCE-PROVENANCE.json").read_bytes()
    pins=receipt["package"]["files"]
    need(folder.name==receipt["workspace_relative_path"]==label and
         receipt["status"]=="FILES_INSTALLED_NOT_EXECUTED" and receipt["sha256"]==sha and
         exact(provenance)["candidate_commit"]==commit and
         pin(provenance)==pins["SOURCE-PROVENANCE.json"],"BOUND_INTENT_WRONG_INSTALLED_BASELINE")
    for item in (*members,"preview/launch.py"):
        path=folder/item
        need(path.resolve(strict=True)==path and pin(path.read_bytes())==pins[item],
             "BOUND_INTENT_INSTALLED_MEMBER_DRIFT")
    return folder


def exercise(new,old,root):
    sys.path.insert(0,str(new))
    try:
        from distillflow import edit_cli, edit_intent_preflight, file_personal, personal_prepare_cli as prep
    finally:
        sys.path.pop(0)
    for item in (edit_cli,edit_intent_preflight,file_personal,prep):
        name=item.__name__.rsplit(".",1)[1]+".py"
        need(Path(item.__file__).resolve(strict=True)==new/"distillflow"/name,
             "BOUND_INTENT_DIRECT_WITNESS_NOT_INSTALLED")

    nlaunch, olaunch=new/"preview"/"launch.py",old/"preview"/"launch.py"
    originals=root/"source"
    originals.mkdir()
    source,helper=originals/TARGET,originals/HELPER
    source.write_bytes(MAIN)
    helper.write_bytes(DEP)
    old_orig=snapshot(originals)
    installations=(snapshot(new),snapshot(old))

    def prepare_args(work,task,pair):
        args=("--source",str(source),"--sha256",pin(MAIN),"--length",str(len(MAIN)),
              "--project",PROJECT,"--symbol","bump","--task",task,"--work",str(work),
              "--approve-local-snapshot")
        return args + (("--dependency",str(helper),"--dependency-sha256",pin(DEP),"--dependency-length",
                        str(len(DEP)),"--approve-local-dependency") if pair else ())

    def prepared(label,task,pair,retain=True):
        work=root/label
        proc=invoke(nlaunch,root,"prepare",*prepare_args(work,task,pair),*((FLAG,) if retain else ()))
        out=response(proc,"PREPARED",0,"BOUND_INTENT_NATIVE_PREPARE_FAILED")
        required_keys={"status","spec","manifest_sha256","authorized_dispatch"}
        need(set(out)==(required_keys|{"edit_intent_sha256"} if retain else required_keys)
             and out["authorized_dispatch"] is False,"BOUND_INTENT_PREPARED_RECEIPT_FIELDS")
        spec=work/"edit-spec.json"
        manifest=out["manifest_sha256"]
        raw=spec.read_bytes()
        rec=exact(raw)
        need(Path(out["spec"])==spec and type(manifest) is str and
             re.fullmatch("[a-f0-9]{64}",manifest) and rec["task"].encode()==task.encode()
             and rec["target"]==TARGET and rec["symbol"]=="bump" and rec["required"]==([HELPER] if pair else [])
             and list(rec["files"])==sorted([TARGET,HELPER] if pair else [TARGET]) and
             set(rec)=={"installation","files","task","target","symbol","required"},
             "BOUND_INTENT_NATIVE_SPEC_SCHEMA_CHANGED")
        receipt_hashes={}
        ids=set()
        for label,marker,body in ((TARGET,"intake-attempt.json",MAIN),(HELPER,"dependency-attempt.json",DEP)):
            if label not in rec["files"]:
                continue
            attempt=exact((work/marker).read_bytes())
            info=file_personal.FileInstallation(**attempt["installation"])
            reading=file_personal.FilePersonal(info,project_id=PROJECT,principal_id="operator",
                                                mode=file_personal.FileMode.RECOVERY)
            proof=reading.reconcile(attempt["file_task_id"])
            need(attempt["installation"]==rec["installation"] and attempt["authorized_dispatch"] is False
                 and proof["status"]=="DELIVERED" and proof["receipt"]["actual_sha256"]==pin(body)
                 and proof["receipt"]["actual_bytes"]==len(body) and
                 proof["receipt_sha256"]==rec["files"][label]["receipt_sha256"],
                 "BOUND_INTENT_NATIVE_DELIVERY_PROOF")
            ids.add(attempt["file_task_id"])
            receipt_hashes[label]=proof["receipt_sha256"]
        need(len(ids)==(2 if pair else 1),"BOUND_INTENT_FILE_APPROVALS_NOT_DISTINCT")
        expect=out.get("edit_intent_sha256")
        if retain:
            need(expect==retained_pin(rec,manifest),"BOUND_INTENT_INDEPENDENT_CANONICAL_PIN_DISAGREEMENT")
        return spec,manifest,expect,rec,receipt_hashes

    def argv(spec,manifest,output,*intent):
        return ("--spec",str(spec),"--manifest-sha256",manifest,"--out",str(output),*intent)

    def render(launcher,spec,manifest,output,task,*flag):
        observed=response(invoke(launcher,root,"preview",*argv(spec,manifest,output,*flag)),
                          "PREVIEW",0,"BOUND_INTENT_NATIVE_PREVIEW_FAILED")
        raw=output.read_bytes()
        data=exact(raw)
        req=data["request_utf8"].encode()
        stored=exact(req)["messages"][0]["content"].encode()
        need(observed["request_sha256"]==data["request_sha256"]==pin(req)
             and observed["artifact_sha256"]==pin(raw) and data["manifest_sha256"]==manifest
             and data["source_sha256"]==pin(MAIN) and data["target"]==TARGET
             and ("--- Task ---\n"+task+"\nEdit only the body of top-level function bump in main.py.").encode()
                 in stored,
             "BOUND_INTENT_ACTUAL_REQUEST_SCOPE")
        return raw,req

    def propose_spec(name,rec):
        p=root/(name+".json")
        p.write_bytes(wire(rec,ascii_only=False))
        return p

    pair, manifest, keep, doc, pair_receipts = prepared("new-pair",A,True)
    single, single_manifest, single_keep, seq, single_receipts = prepared("new-single",SINGLE,False)
    previous= snapshot(pair.parent),snapshot(single.parent)
    pair_raw,pair_req=render(nlaunch,pair,manifest,root/"new-pair-exact.json",A,EXPECT,keep)
    legacy_raw,legacy_req=render(olaunch,pair,manifest,root/"old-pair-a.json",A)
    unbound_raw,unbound_req=render(nlaunch,pair,manifest,root/"new-pair-unbound.json",A)
    need(pair_raw==legacy_raw==unbound_raw and pair_req==legacy_req==unbound_req,
         "BOUND_INTENT_MATCHING_A_NOT_BYTE_COMPATIBLE")
    pure1,pure1_req=render(nlaunch,single,single_manifest,root/"new-single-bound.json",
                           SINGLE,EXPECT+"="+single_keep)
    pure2,_=render(olaunch,single,single_manifest,root/"old-single.json",SINGLE)
    pure3,_=render(nlaunch,single,single_manifest,root/"new-single-unbound.json",SINGLE)
    need(pure1==pure2==pure3,"BOUND_INTENT_MATCHING_SINGLE_NOT_BYTE_COMPATIBLE")

    # Only escape spelling differs from the real prepared A; catalogue order and
    # decoded raw UTF-8 content match. New equals-form pin must still accept it.
    same=root/"equivalent-escaped.json"
    same.write_bytes(wire(doc,ascii_only=True))
    rewritten,_=render(nlaunch,same,manifest,root/"new-equivalent.json",A,EXPECT+"="+keep)
    need(same.read_bytes()!=pair.read_bytes() and exact(same.read_bytes())==doc
         and rewritten==pair_raw,"BOUND_INTENT_ESCAPE_SPELLING_FALSE_POSITIVE")
    for idx, mode in enumerate(((EXPECT,keep),(EXPECT+"="+keep,))):
        direct_out=root/f"trusted-direct-matching-{idx}.json"
        response(direct(edit_cli.main,("preview",*argv(pair,manifest,direct_out,*mode))),
                 "PREVIEW",0,"BOUND_INTENT_DIRECT_MATCHING_PIN_FAILED")
        need(direct_out.read_bytes()==pair_raw,"BOUND_INTENT_DIRECT_PREVIEW_BYTES_CHANGED")
    changed=propose_spec("changed-task",dict(doc,task=B))
    old_b,old_req_b=render(olaunch,changed,manifest,root/"historical-b.json",B)
    new_b,new_req_b=render(nlaunch,changed,manifest,root/"optional-unbound-b.json",B)
    content_a=exact(pair_req)["messages"][0]["content"]
    content_b=exact(old_req_b)["messages"][0]["content"]
    need(old_b==new_b and old_req_b==new_req_b and pin(old_req_b)!=pin(pair_req)
         and content_a.count(A)==1 and content_b.count(B)==1 and B not in content_a and A not in content_b
         and content_a.replace(A,B,1)==content_b,
         "BOUND_INTENT_BASELINE_REQUEST_B_NOT_REPRODUCED")

    conflicted_file=propose_spec("conflicted",dict(doc,task=CONFLICT))
    changes = [
        ("different_task",changed,manifest,keep),
        ("different_Target",propose_spec("change-target",dict(doc,target=HELPER)),manifest,keep),
        ("different_symbol",propose_spec("change-symbol",dict(doc,symbol="other")),manifest,keep),
        ("different_required",propose_spec("remove-required",dict(doc,required=[])),manifest,keep),
        ("different_crlf",propose_spec("change-endings",dict(doc,task=A.replace("\r\n","\n"))),manifest,keep),
        ("wrong_valid_pin",pair,manifest,wrong(keep)),
        ("cross_catalogue_same_pin",single,single_manifest,keep),
        ("valid_catalogue_wrong_scope",propose_spec("bad-static-scope",
             dict(doc,required=["not-authorized-fixture.py"])),manifest,keep),
        ("invalid_task_type",propose_spec("invalid-task-type",dict(doc,task=17)),manifest,keep),
        ("conflict_before_021",conflicted_file,manifest,keep),
    ]
    two= dict(doc,required=[HELPER,TARGET])
    reverse=dict(doc,required=[TARGET,HELPER])
    keep_order=retained_pin(two,manifest)
    disordered=retained_pin(reverse,manifest)
    need(keep_order!=disordered and disordered!=keep,"BOUND_INTENT_ORDER_NOT_INDEPENDENT")
    # Test-only externally retained pin on the known public copy; product PREPARED
    # grants only one optional dependency. This isolates ordering as an input.
    ordered=propose_spec("order-control-trusted",two)
    _=render(nlaunch,ordered,manifest,root/"ordered-control.json",A,EXPECT,keep_order)
    changes.append(("changed_required_order",propose_spec("reordered-required",reverse),manifest,keep_order))

    refused=root/"never-created.json"
    occupied=root/"new-pair-exact.json"
    held=[]
    def guard_preview(spec,ma,options):
        with ExitStack() as protect:
            denied=[]
            for obj,name in ((edit_cli,"FilePersonal"),(edit_cli.LocalContext,"open"),
                             (edit_cli,"CodeEdit"),(edit_cli,"DeepSeek"),(edit_cli,"check_task")):
                denied.append(protect.enter_context(patch.object(obj,name,
                              side_effect=AssertionError("unexpected edit effect"))))
            save=Path.open
            writes=[]
            def observed_open(p,mode="r",*a,**kw):
                if any(c in mode for c in "xwa+"):
                    writes.append(p)
                    raise AssertionError("unexpected write")
                return save(p,mode,*a,**kw)
            protect.enter_context(patch.object(Path,"open",new=observed_open))
            deny(direct(edit_cli.main,("preview",*argv(spec,ma,refused,*options))))
            need(all(x.call_count==0 for x in denied) and not writes,
                 "BOUND_INTENT_LATE_OR_UNAUTHORIZED_PREVIEW_CALL")
        need(not refused.exists(),"BOUND_INTENT_REFUSAL_GENERATED_ARTIFACT")

    for label,path,ma,expected in changes:
        deny(invoke(nlaunch,root,"preview",*argv(path,ma,refused,EXPECT,expected)))
        guard_preview(path,ma,(EXPECT,expected))
        held.append(label)
    for label,options in (("expected_pin_missing_value",(EXPECT,)),
                          ("expected_pin_not_hex",(EXPECT,"DO_NOT_ECHO_INVALID_PIN")),
                          ("expected_pin_uppercase",(EXPECT,keep.upper())),
                          ("expected_pin_duplicate",(EXPECT,keep,EXPECT+"="+keep))):
        deny(invoke(nlaunch,root,"preview",*argv(pair,manifest,refused,*options)))
        guard_preview(pair,manifest,options)
        held.append(label)
    for option, sub in ((EXPECT, "preview"), (FLAG, "prepare")):
        deny(invoke(nlaunch,root,option,"PUBLIC_TEST_INPUT",sub))
        deny(invoke(nlaunch,root,option+"=PUBLIC_TEST_INPUT",sub))
        held.append(sub+"_pin_switch_before_command")
    deny(invoke(nlaunch,root,"preview",*argv(changed,manifest,occupied,EXPECT,keep)))
    need(occupied.read_bytes()==pair_raw,"BOUND_INTENT_REFUSAL_OVERWROTE_ARTIFACT")
    # 021 remains effective after the correct opt-in comparison; the legacy
    # unbound branch also still clarifies, rather than downgrading or guessing.
    conflicted_pin=retained_pin(exact(conflicted_file.read_bytes()),manifest)
    for args in [(),(EXPECT,conflicted_pin)]:
        clar=response(invoke(nlaunch,root,"preview",*argv(conflicted_file,manifest,refused,*args)),
                      "CLARIFICATION_REQUIRED",2,"BOUND_INTENT_021_CLARIFICATION_LOST")
        need(clar.get("ranges") and clar["authorized_dispatch"] is False and not refused.exists(),
             "BOUND_INTENT_021_CLARIFICATION_LOST")

    duplicate_work=root/"duplicate-cannot-start"
    for label,flags in (("retain_duplicate",(FLAG,FLAG)),("retain_value_misuse",(FLAG+"=x",)),
                        ("preview_option_on_prepare",(EXPECT,keep))):
        arguments=prepare_args(duplicate_work,A,True)+flags
        deny(invoke(nlaunch,root,"prepare",*arguments))
        with patch.object(prep,"_engine",side_effect=AssertionError("unexpected FILE")) as engine:
            deny(direct(prep.main,arguments))
            need(engine.call_count==0 and not duplicate_work.exists(),
                 "BOUND_INTENT_BAD_PREPARE_TOUCHED_FILE")
        held.append(label)
    with patch.object(edit_cli,"_run",side_effect=AssertionError("unexpected external route")) as later:
        for verb in ("send","reconcile"):
            deny(direct(edit_cli.main,(verb,*argv(pair,manifest,refused,EXPECT,keep))))
        need(later.call_count==0,"BOUND_INTENT_MISUSE_REACHED_OTHER_ROUTE")

    missing=root/"faulted-native-publication"
    with patch.object(prep,"_publish_spec",side_effect=OSError("synthetic final spec publication failure")) as fault:
        result=direct(prep.main,prepare_args(missing,A,True)+(FLAG,))
    got=response(result,"HOLD",2,"BOUND_INTENT_FAULTED_PUBLISH_NOT_HELD")
    need(fault.call_count==1 and "edit_intent_sha256" not in got and "spec" not in got and
         not (missing/"edit-spec.json").exists() and
         (missing/"intake-attempt.json").exists() and (missing/"dependency-attempt.json").exists(),
         "BOUND_INTENT_PIN_EXPOSED_BEFORE_PUBLICATION")

    _spec,_ma,no_pin,_doc,_receipts=prepared("new-plain-legacy",A,False,retain=False)
    need(no_pin is None and not refused.exists() and (snapshot(pair.parent),snapshot(single.parent))==previous
         and snapshot(originals)==old_orig and (snapshot(new),snapshot(old))==installations,
         "BOUND_INTENT_ORIGINALS_OR_STABLE_SCOPES_CHANGED")
    return {"pair_native_receipts":pair_receipts,"single_native_receipts":single_receipts,
            "old_B_request_sha256":pin(old_req_b),"bound_A_request_sha256":pin(pair_req),
            "bound_A_preview_sha256":pin(pair_raw),"bound_single_request_sha256":pin(pure1_req),
            "independent_pair_pin":keep,"independent_single_pin":single_keep,
            "new_optional_without_pin_still_supports_legacy":True,
            "new_bound_A_matches_verified_old":True,"changed_B_refused_before_FILE_when_pin_selected":True,
            "publication_failure_no_pin":True,"actual_refusal_cases":held,
            "legacy_021_still_clarifies_when_bound_or_unbound":True,
            "direct_observed_effect_calls_on_rejection":0,"system_telemetry":"not_measured"}


def main(new,old,scratch,commit,bundle):
    need(os.name=="nt" and not ctypes.windll.shell32.IsUserAnAdmin()
         and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
         "BOUND_INTENT_ORDINARY_WINDOWS_REQUIRED")
    need(re.fullmatch("[a-f0-9]{40}",commit) and re.fullmatch("[a-f0-9]{64}",bundle),
         "BOUND_INTENT_PINS_INVALID")
    base=("distillflow/edit_cli.py","distillflow/personal_prepare_cli.py","distillflow/file_personal.py")
    new=installed(new,NEW_LABEL,commit,bundle,(*base,"distillflow/edit_intent_preflight.py"))
    old=installed(old,OLD_LABEL,OLD_COMMIT,OLD_ARCHIVE,base)
    scratch=Path(scratch).resolve(strict=True)
    need(not scratch.is_relative_to(new) and not scratch.is_relative_to(old) and
         not any((p/".git").exists() for p in (Path.cwd(),*Path.cwd().parents)),
         "BOUND_INTENT_OUTSIDE_CHECKOUT_REQUIRED")
    with TemporaryDirectory(prefix="bound-intent-022-",dir=scratch) as td:
        report=exercise(new,old,Path(td).resolve())
    return {"status":"INSTALLED_W06_EDIT_INTENT_BINDING_PASS","candidate_commit":commit,
            "bundle_sha256":bundle,"historical_commit":OLD_COMMIT,"historical_bundle_sha256":OLD_ARCHIVE,
            "provider_dispatch":False,"owner_machine":"not_run","formal_acceptance":False,
            "release":False,**report}


if __name__=="__main__":
    try:
        out=main(*sys.argv[1:])
    except Exception as exc:
        why=exc.args[0] if type(exc) is RuntimeError and exc.args else None
        if not isinstance(why,str) or not re.fullmatch(r"BOUND_INTENT_[A-Z_0-9]{3,68}",why):
            types={OSError:"OS",FileNotFoundError:"FILE",PermissionError:"PERMISSION",TypeError:"TYPE",
                   KeyError:"KEY",ValueError:"VALUE",subprocess.TimeoutExpired:"TIMEOUT"}
            ln=next((f.lineno for f in reversed(traceback.extract_tb(exc.__traceback__))
                     if f.filename==__file__),0)
            why=f"BOUND_INTENT_WITNESS_{types.get(type(exc),'OTHER')}_LINE_{ln}"
        print(json.dumps({"status":"HOLD","reason":why,"release":False},sort_keys=True))
        raise SystemExit(2)
    print(json.dumps(out,sort_keys=True))
