"""Ordinary Windows, checked offline kit: two snapshots to first plan, then stop."""
import ctypes
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import traceback

PRODUCT = "31ac838cacb3a1d3cde8ea256638b0f2bfaa145a"
INNER = "0acc774b09cd91b844831d462e654c6291c39eb47e70de82170bd5f019ce2ec4"
LABEL = "distillflow-personal-cloud@0.16.0"
PROJECT = "public-half-fixture"
TASK = "Round odd values up."
TARGET = "logic.py"
SYMBOL = "half"
DEP = "half_context.py"
PRIMARY = b"def half(n):\n    return n // 2\n"
HELPER = b"# Public half fixture context only.\n"
CANDIDATE = b"def half(n):\n    return (n + 1) // 2\n"
PROFILE = "DF.W07.PUBLIC-HALF.FIXTURE/1"
PAIR_PROFILE = "DF.W07.PUBLIC-HALF-REQUIRED.FIXTURE/1"
OLD_PIN = "b4b29bd2e2f03f1866076268291b11473dd5a6340b3991774dbdf928ec95a986"
PAIR_PIN = "8c380f59e141443652bd7a040eece19332337bb23b449e8c6e3b72639bda0483"
SOURCE_PIN = "247b1b9b6d41200b8d422d793f53d8b58650ffc82169ea7a0c31be11675d6730"
DEPENDENCY_PIN = "acd850809cc337e7c3654ea59f4fca85d2e4fc149faf903b28ff883c7385c309"
POLICY_PIN = "9c2106ed8cbc4fd5fe3c5631918da6fc6c359e4a1f6b2dce7f8ca38a4573c27b"
PROPOSAL_PIN = "ac2a83671ee3a7ad0f36eee5518778e411c1450ba7170c0c89ba063be8ed0261"
DIFF = ("--- a/logic.py\n+++ b/logic.py\n@@ -1,2 +1,2 @@\n def half(n):\n"
        "-    return n // 2\n+    return (n + 1) // 2")
TX = "kit-first-plan-019"
_ALLOWED_STAGE = {"prepare", "preview", "fixture-plan"}
_RUNTIME = {"SYSTEMROOT","WINDIR","SYSTEMDRIVE","TEMP","TMP","USERPROFILE","LOCALAPPDATA","PATH"}


def need(ok, tag):
    if not ok:
        raise RuntimeError(tag)


def pin(data):
    return sha256(data).hexdigest()


def wire(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def digest(value):
    return pin(wire(value))


def json_read(raw):
    def distinct(pairs):
        record = {}
        for key, value in pairs:
            need(key not in record, "FIRST_PLAN_DUPLICATE_OUTPUT_KEY")
            record[key] = value
        return record
    return json.loads(raw, object_pairs_hook=distinct)


def snap(directory):
    return {p.relative_to(directory).as_posix():
             (pin(p.read_bytes()), p.stat().st_mtime_ns) if p.is_file() else None
            for p in directory.rglob("*")}


def probe(launch, cwd, command, *args):
    need(command in _ALLOWED_STAGE, "FIRST_PLAN_TEST_ACTION_OUT_OF_SCOPE")
    return subprocess.run(
        [sys.executable, "-I", "-B", "-S", str(launch), command, *map(str, args)],
        cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=25, check=False,
        env={k:v for k,v in os.environ.items() if k.upper() in _RUNTIME})


def parsed(process, expected, stage, rc=0):
    need(process.returncode == rc and not process.stderr and len(process.stdout.splitlines()) == 1,
         stage)
    r = json_read(process.stdout)
    need(r["status"] == expected, stage)
    return r


def main(install, scratch, commit, bundle_pin):
    need(os.name == "nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
         and not ctypes.windll.shell32.IsUserAnAdmin(), "FIRST_PLAN_ORDINARY_ISOLATED_REQUIRED")
    need(commit == PRODUCT and bundle_pin == INNER, "FIRST_PLAN_FIXED_INNER_REQUIRED")
    need("PYTHONPATH" not in os.environ and "PYTHONHOME" not in os.environ
         and shutil.which("git") is None and not any(
            (p / ".git").exists() for p in (Path.cwd(), *Path.cwd().parents)),
         "FIRST_PLAN_CHECKOUT_OR_GIT_PRESENT")
    stage, scratch = Path(install).resolve(strict=True), Path(scratch).resolve(strict=True)
    need(stage.name == LABEL and not stage.is_relative_to(scratch)
         and not scratch.is_relative_to(stage), "FIRST_PLAN_WORKSPACE_SCOPE")
    # Cross-check official same-directory install records before selecting the
    # installed FILE reader. Outer PS has already verified archive pins.
    receipt = json_read((stage / "bundle-manifest.json").read_bytes())
    provenance = (stage / "SOURCE-PROVENANCE.json").read_bytes()
    file_entries = receipt["package"]["files"]
    member = stage / "distillflow" / "file_personal.py"
    need(receipt["status"] == "FILES_INSTALLED_NOT_EXECUTED" and receipt["sha256"] == INNER
         and receipt["workspace_relative_path"] == LABEL and
         json_read(provenance)["candidate_commit"] == PRODUCT and
         file_entries["SOURCE-PROVENANCE.json"] == pin(provenance) and
         file_entries["distillflow/file_personal.py"] == pin(member.read_bytes()),
         "FIRST_PLAN_INSTALL_RECORD_NOT_BOUND")
    launcher = stage / "preview" / "launch.py"
    need(file_entries["preview/launch.py"] == pin(launcher.read_bytes()),
         "FIRST_PLAN_LAUNCHER_PIN_MISMATCH")

    sys.path.insert(0, str(stage))
    try:
        from distillflow import file_personal
    finally:
        sys.path.pop(0)
    need(Path(file_personal.__file__).resolve(strict=True) == member,
         "FIRST_PLAN_FILE_READER_NOT_INSTALLED")

    policy = {"symbol":SYMBOL,"timeout_ms":5000,
              "cases":[{"args":[4],"expected":2},{"args":[5],"expected":3}]}
    one = {"profile":PROFILE,"project_id":PROJECT,"task":TASK,"target":TARGET,"symbol":SYMBOL,
            "source_utf8":PRIMARY.decode(),"candidate_utf8":CANDIDATE.decode(),"policy":policy}
    descriptor = {"half_fixture_sha256":OLD_PIN,"profile":PAIR_PROFILE,"required":[{
        "label":DEP,"length":36,"sha256":DEPENDENCY_PIN,"utf8":HELPER.decode()}]}
    proposal = {"profile":PROFILE,"status":"SYNTHETIC_FIXTURE","decision":"FIXED_PUBLIC_FIXTURE",
                "fixture_sha256":OLD_PIN,"target":TARGET,"symbol":SYMBOL,"diff":DIFF,
                "source_sha256":SOURCE_PIN,"proposed_sha256":pin(CANDIDATE),
                "proposed_utf8":CANDIDATE.decode()}
    need((len(PRIMARY), len(HELPER)) == (31,36) and pin(PRIMARY) == SOURCE_PIN
         and pin(HELPER) == DEPENDENCY_PIN and digest(one) == OLD_PIN
         and digest(descriptor) == PAIR_PIN and digest(proposal) == PROPOSAL_PIN
         and pin(b"DF.W07.PATCH.INTEGER-TEST/1\x00" + wire(policy)) == POLICY_PIN,
         "FIRST_PLAN_PUBLIC_FIXTURE_PINS_CHANGED")

    installed_before = snap(stage)
    with TemporaryDirectory(prefix="kit-first-plan-", dir=scratch) as temp:
        root = Path(temp).resolve()
        source, tx = root / "source", root / "transactions"
        source.mkdir()
        tx.mkdir()
        primary, helper = source / TARGET, source / DEP
        primary.write_bytes(PRIMARY)
        helper.write_bytes(HELPER)
        original = snap(source)

        def prepare(work, dep_args):
            return probe(launcher, root, "prepare", "--source", primary, "--sha256", SOURCE_PIN,
                         "--length", len(PRIMARY), "--project", PROJECT, "--symbol", SYMBOL,
                         "--task", TASK, "--work", work, "--approve-local-snapshot", *dep_args)

        dep_options = ("--dependency", helper, "--dependency-sha256", DEPENDENCY_PIN,
                       "--dependency-length", len(HELPER), "--approve-local-dependency")
        negative = []
        for label, switches in (
            ("missing_dependency_path", dep_options[2:]),
            ("missing_dependency_approval", dep_options[:-1]),
        ):
            location = root / label
            error = prepare(location, switches)
            rejected = parsed(error, "REJECTED", "FIRST_PLAN_DEP_APPROVAL_NOT_REFUSED", rc=2)
            need(not location.exists() and rejected["authorized_dispatch"] is False
                 and rejected["reason"] == "DEPENDENCY_APPROVAL_REQUIRED"
                 and "spec" not in rejected, "FIRST_PLAN_UNAPPROVED_PREPARE_LEFT_STATE")
            negative.append(label)

        def prepare_preview(label, switches):
            work = root / (label + "-intake")
            planned = parsed(prepare(work, switches), "PREPARED", "FIRST_PLAN_PREPARE_FAILED")
            manifest = planned["manifest_sha256"]
            spec_path, pre = work / "edit-spec.json", root / (label + "-preview.json")
            need(not planned["authorized_dispatch"] and
                 Path(planned["spec"]).resolve(strict=True) == spec_path and
                 re.fullmatch(r"[a-f0-9]{64}", manifest), "FIRST_PLAN_PREPARED_SCOPE")
            stable = snap(work)
            preview = parsed(
                probe(launcher, root, "preview", "--spec", spec_path, "--manifest-sha256", manifest,
                      "--out", pre), "PREVIEW", "FIRST_PLAN_PREVIEW_FAILED")
            raw = pre.read_bytes()
            row = json_read(raw)
            req = row["request_utf8"].encode("utf-8")
            need(preview["artifact_sha256"] == pin(raw) and
                 preview["request_sha256"] == row["request_sha256"] == pin(req) and
                 row["manifest_sha256"] == manifest and row["status"] == "PREVIEW" and
                 row["source_sha256"] == SOURCE_PIN and row["target"] == TARGET and
                 row["symbol"] == SYMBOL and snap(work) == stable,
                 "FIRST_PLAN_PREVIEW_SCOPE_OR_WRITES")
            return spec_path, pre, manifest, raw, row

        pair_spec, pair_pre, manifest, raw_preview, pre_doc = prepare_preview("pair", dep_options)
        spec = json_read(pair_spec.read_bytes())
        need(spec["task"] == TASK and spec["symbol"] == SYMBOL and spec["target"] == TARGET
             and spec["required"] == [DEP] and set(spec["files"]) == {TARGET,DEP},
             "FIRST_PLAN_SPEC_CHANGED_TARGET")
        installation = spec["installation"]
        catalog_record = ["DF.W07.Q02.PERSONAL.LOCAL-CONTEXT/1.0",
                          [installation[k] for k in ("database", "principal_id", "project_id", "salt", "store")],
                          [[name, proof, None] for name, proof in spec["files"].items()]]
        canonical_catalog = json.dumps(catalog_record, ensure_ascii=True, sort_keys=True,
                                       separators=(",", ":"), allow_nan=False).encode("ascii")
        need(pin(canonical_catalog) == manifest, "FIRST_PLAN_CATALOG_DIGEST_MISMATCH")
        content = json_read(pre_doc["request_utf8"])["messages"][0]["content"]
        need({tuple(x) for x in pre_doc["selection"]} ==
             {(TARGET,0,len(PRIMARY)),(DEP,0,len(HELPER))} and len(pre_doc["selection"]) == 2
             and content.count("--- " + DEP + " (current, byte 0) ---\n" + HELPER.decode() + "\n") == 1
             and "Edit only the body of top-level function half in logic.py." in content,
             "FIRST_PLAN_REQUIRED_SNAPSHOT_NOT_EXACT")

        marker_ids, receipts = set(), {}
        for name, marker, value, content_pin in (
            (TARGET, "intake-attempt.json", PRIMARY, SOURCE_PIN),
            (DEP, "dependency-attempt.json", HELPER, DEPENDENCY_PIN),
        ):
            note = json_read((pair_spec.parent / marker).read_bytes())
            need(note["installation"] == spec["installation"] and
                 note["authorized_dispatch"] is False, "FIRST_PLAN_AUDIT_UNBOUND")
            install_state = file_personal.FileInstallation(**note["installation"])
            file_reader = file_personal.FilePersonal(install_state, principal_id="operator",
                         project_id=PROJECT, mode=file_personal.FileMode.RECOVERY)
            actual = file_reader.reconcile(note["file_task_id"])
            expected = spec["files"][name]
            need(actual["status"] == "DELIVERED" and actual["task"] == note["file_task_id"] and
                 actual["expected_sha256"] == expected["expected_sha256"] == content_pin and
                 actual["expected_bytes"] == expected["expected_bytes"] == len(value) and
                 actual["receipt"]["actual_sha256"] == content_pin and
                 actual["receipt"]["actual_bytes"] == len(value) and
                 actual["receipt"] == expected["receipt"] and
                 actual["receipt_sha256"] == expected["receipt_sha256"],
                 "FIRST_PLAN_NATIVE_RECEIPT_MISMATCH")
            marker_ids.add(note["file_task_id"])
            receipts[name] = actual["receipt_sha256"]
        need(len(marker_ids) == 2 and len(set(receipts.values())) == 2,
             "FIRST_PLAN_FILE_APPROVALS_NOT_DISTINCT")

        single_spec, single_pre, single_manifest, single_raw, _ = prepare_preview("single", ())
        req_pin, preview_pin = pre_doc["request_sha256"], pin(raw_preview)
        intent = {"profile":"DF.W07.PATCH.ISOLATED/1","root":str(tx),"transaction_id":TX,
            "scope":PROFILE + ":" + digest([PAIR_PROFILE,manifest,req_pin,preview_pin,PAIR_PIN]),
            "source_root":str(source),"source":str(primary),"target":TARGET,"symbol":SYMBOL,
            "source_sha256":SOURCE_PIN,"proposal_sha256":PROPOSAL_PIN,"candidate_sha256":pin(CANDIDATE),
            "policy_sha256":POLICY_PIN,"case_count":2,"release":False,"fixture_profile":PROFILE}
        intent_pin = digest(intent)
        apply_pin, test_pin = digest(["apply-isolated",intent_pin]), digest(["test-before-and-after",intent_pin])

        def choices(sp, ma, prev, sha):
            return ("--root", tx, "--workspace", source, "--transaction-id", TX, "--spec", sp,
                    "--manifest-sha256", ma,"--preview",prev,"--preview-sha256",sha,"--fixture-sha256",PAIR_PIN)

        def check_plan(sp, ma, prev, sha, *, good=False):
            stable = snap(root)
            process = probe(launcher, root, "fixture-plan", *choices(sp, ma, prev, sha))
            if good:
                expected = {"status":"FIXTURE_PLAN","intent":intent,"intent_sha256":intent_pin,
                            "apply_sha256":apply_pin,"test_sha256":test_pin,"diff":DIFF,"release":False}
                observed = parsed(process, "FIXTURE_PLAN", "FIRST_PLAN_LAUNCHER_PLAN_FAILED")
                need(wire(observed) == wire(expected) and apply_pin != test_pin,
                     "FIRST_PLAN_NOT_INDEPENDENT_EXPECTED_INTENT")
            else:
                denied = parsed(process, "HOLD", "FIRST_PLAN_NEGATIVE_NOT_HELD", rc=2)
                need(denied == {"status":"HOLD","reason":"CHECK_SCOPE_PINS_OR_STATE","release":False},
                     "FIRST_PLAN_NEGATIVE_EXPOSED_PLAN")
            need(snap(root) == stable and not any(tx.iterdir()) and snap(source) == original,
                 "FIRST_PLAN_TOUCHED_ORIGINALS_OR_CREATED_TRANSACTION")

        check_plan(pair_spec, manifest, pair_pre, preview_pin, good=True)
        check_plan(single_spec, single_manifest, single_pre, pin(single_raw))
        negative.append("single_snapshot_as_pair")
        wrong = ("0" if preview_pin[0] != "0" else "1") + preview_pin[1:]
        check_plan(pair_spec, manifest, pair_pre, wrong)
        negative.append("wrong_preview_pin")
        body = pre_doc["request_utf8"].replace(TASK, "Round odd values down.", 1)
        need(body != pre_doc["request_utf8"], "FIRST_PLAN_TAMPER_TARGET_ABSENT")
        reminted = json.dumps(dict(pre_doc, request_utf8=body,
                                   request_sha256=pin(body.encode("utf-8"))),
                              ensure_ascii=True, allow_nan=False, indent=2).encode("ascii")
        altered = root / "tamper.json"
        altered.write_bytes(reminted)
        check_plan(pair_spec, manifest, altered, pin(reminted))
        negative.append("changed_preview_with_new_pins")
        need(snap(stage) == installed_before, "FIRST_PLAN_CHANGED_INSTALLATION")
        return {"status":"INSTALLED_W14_OFFLINE_KIT_FIRST_PLAN_PASS",
                "candidate_commit":PRODUCT,"bundle_sha256":INNER,"package_label":LABEL,
                "fixture_sha256":PAIR_PIN,"manifest_sha256":manifest,"request_sha256":req_pin,
                "preview_sha256":preview_pin,"intent_sha256":intent_pin,"diff_sha256":pin(DIFF.encode()),
                "native_file_receipt_sha256":receipts, "approved_file_snapshots":2,
                "distinct_operation_digest_values_verified":True,
                "one_required_dependency_occurrence":True,"primary_only_target":True,
                "launcher_verbs_exercised":["prepare","preview","fixture-plan"],
                "first_plan_scope":"same_ordinary_kit_install_before_cleanup",
                "no_observed_transactions_or_source_writes":True,
                "only_prepare_stage_created_observed_file_audit_records":True,
                "formal_acceptance":False,"release":False,"owner_machine":"not_run",
                "negative_cases":negative}


if __name__ == "__main__":
    try:
        result = main(*sys.argv[1:])
    except Exception as exc:
        tag = exc.args[0] if type(exc) is RuntimeError and exc.args else None
        if not isinstance(tag, str) or not re.fullmatch(r"FIRST_PLAN_[A-Z_0-9]{3,62}", tag):
            category = {OSError:"OS",FileNotFoundError:"FILE",PermissionError:"PERMISSION",
                        TypeError:"TYPE",ValueError:"VALUE",KeyError:"KEY",
                        subprocess.TimeoutExpired:"TIMEOUT"}.get(type(exc),"OTHER")
            last = next((f.lineno for f in reversed(traceback.extract_tb(exc.__traceback__))
                         if f.filename == __file__), 0)
            tag = f"FIRST_PLAN_WITNESS_{category}_L{last}"
        print(json.dumps({"status":"HOLD","reason":tag,"release":False}, sort_keys=True))
        raise SystemExit(2)
    print(json.dumps(result, sort_keys=True))
