"""Check the installed, fixed two-snapshot public half transaction on Windows."""
import ctypes
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory

# Same protected CI tool input folder; existing independently pinned public-half
# harness constants/helpers only. Its __main__ (and its old test) are not run here.
_helper = Path(__file__).resolve(strict=True).with_name("check_personal_cloud_half_transaction.py")
_existing = runpy.run_path(str(_helper), run_name="_fixture_existing_half_helpers")
for _name in ("ORIGINAL", "CHANGED", "TX_PROFILE", "TARGET", "SYMBOL", "DIFF",
              "fixture_pins", "expect_verdict", "sha", "need", "pin", "wrong",
              "run", "snapshot", "exact_json"):
    globals()[_name] = _existing[_name]

def _public_half_required(stage, launcher, root):
    """Installed separate native FILE approvals and fixed public no-release trial."""
    from contextlib import redirect_stderr, redirect_stdout
    import io
    from unittest.mock import patch

    source_body, candidate_body = ORIGINAL, CHANGED
    dep_body = b"# Public half fixture context only.\n"
    dep_leaf = "half_context.py"
    dep_pin = "acd850809cc337e7c3654ea59f4fca85d2e4fc149faf903b28ff883c7385c309"
    old_fixture = "b4b29bd2e2f03f1866076268291b11473dd5a6340b3991774dbdf928ec95a986"
    new_fixture = "8c380f59e141443652bd7a040eece19332337bb23b449e8c6e3b72639bda0483"
    new_profile = "DF.W07.PUBLIC-HALF-REQUIRED.FIXTURE/1"
    old_profile = "DF.W07.PUBLIC-HALF.FIXTURE/1"

    def canonical(value):
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=True, allow_nan=False).encode("ascii")

    descriptor = {"half_fixture_sha256": old_fixture, "profile": new_profile,
                  "required": [{"label": dep_leaf, "length": 36, "sha256": dep_pin,
                                "utf8": dep_body.decode("ascii")}]}
    need(pin(dep_body) == dep_pin and len(dep_body) == 36 and
          pin(canonical(descriptor)) == new_fixture, "PINNED_PUBLIC_016_FIXTURE_CHANGED")

    sys.path.insert(0, str(stage))
    try:
        from distillflow import file_personal, patch_transaction, personal_fixture_cli
    finally:
        sys.path.pop(0)
    for module in (file_personal, patch_transaction, personal_fixture_cli):
        leaf = module.__name__.rsplit(".", 1)[1] + ".py"
        need(Path(module.__file__).resolve(strict=True) == stage / "distillflow" / leaf,
              "FIXTURE_TRIAL_IMPORT_NOT_INSTALLED")

    place = root / "public-half-required"
    place.mkdir()
    originals, transactions = place / "originals", place / "transactions"
    originals.mkdir()
    transactions.mkdir()
    primary, dependency = originals / "logic.py", originals / dep_leaf
    primary.write_bytes(source_body)
    dependency.write_bytes(dep_body)
    original_scope = snapshot(originals)

    def parsed(proc, status, label, rc=0):
        label = label.upper().replace("-", "_")
        need(proc.returncode == rc and not proc.stderr and len(proc.stdout.splitlines()) == 1,
              label.upper() + "_BAD_STATUS_OR_STREAM")
        val = json.loads(proc.stdout)
        need(val["status"] == status, label.upper() + "_WRONG_REPLY")
        return val

    def prepare(label, dep_args, source=primary):
        work = place / (label + "-intake")
        proc = run(launcher, place, "prepare", "--source", str(source),
                       "--sha256", pin(source_body), "--length", str(len(source_body)),
                       "--project", "public-half-fixture", "--symbol", "half",
                       "--task", "Round odd values up.", "--work", str(work),
                       "--approve-local-snapshot", *dep_args)
        return work, proc

    def dep_args(path, supplied_pin=dep_pin, confirm=True):
        return ("--dependency", str(path), "--dependency-sha256", supplied_pin,
                "--dependency-length", str(len(dep_body)),
                *(("--approve-local-dependency",) if confirm else ()))

    def capture(label, dep):
        workspace, process = prepare(label, dep)
        cap = parsed(process, "PREPARED", label)
        spec_path = workspace / "edit-spec.json"
        artifact = place / (label + "-preview.json")
        need(Path(cap["spec"]) == spec_path and cap["authorized_dispatch"] is False,
              label.upper() + "_PREPARE_SCOPE")
        seen = parsed(run(launcher, place, "preview", "--spec", str(spec_path),
                              "--manifest-sha256", cap["manifest_sha256"], "--out", str(artifact)),
                      "PREVIEW", label)
        data = artifact.read_bytes()
        report = json.loads(data)
        need(seen["artifact_sha256"] == pin(data) and
              seen["request_sha256"] == pin(report["request_utf8"].encode("utf-8")) ==
              report["request_sha256"] and cap["manifest_sha256"] == report["manifest_sha256"],
              label.upper() + "_PREVIEW_RETAINED_PINS")
        return dict(spec=spec_path, manifest=cap["manifest_sha256"],
                    preview=artifact, preview_pin=seen["artifact_sha256"], request=report)

    double = capture("new", dep_args(dependency))
    single = capture("old", ())
    document = json.loads(double["spec"].read_bytes())
    need(document["required"] == [dep_leaf] and document["target"] == "logic.py"
          and set(document["files"]) == {"logic.py", dep_leaf}
          and document["symbol"] == "half" and document["task"] == "Round odd values up.",
          "TWO_FILE_FIXED_SPEC_SCOPE")
    old_document = json.loads(single["spec"].read_bytes())
    need(old_document["required"] == [] and set(old_document["files"]) == {"logic.py"}
          and not (single["spec"].parent / "dependency-attempt.json").exists(),
          "OLD_FIXTURE_PREPARATION_CHANGED")
    preview = double["request"]
    text = json.loads(preview["request_utf8"])["messages"][0]["content"]
    need(preview["target"] == "logic.py" and preview["symbol"] == "half"
          and preview["source_sha256"] == pin(source_body)
          and len(preview["selection"]) == 2
          and {tuple(item) for item in preview["selection"]} ==
          {("logic.py", 0, len(source_body)), (dep_leaf, 0, len(dep_body))}
          and text.count("--- " + dep_leaf + " (current, byte 0) ---\n" +
                         dep_body.decode("ascii") + "\n") == 1
          and "Edit only the body of top-level function half in logic.py." in text,
          "REQUIRED_DEPENDENCY_NOT_IN_ONLY_PRIMARY_SCOPED_PREVIEW")

    file_receipts = {}
    file_tasks = set()
    for label, marker, raw in (("logic.py", "intake-attempt.json", source_body),
                               (dep_leaf, "dependency-attempt.json", dep_body)):
        note = json.loads((double["spec"].parent / marker).read_bytes())
        need(note["installation"] == document["installation"] and
              note["authorized_dispatch"] is False, "FILE_MARKER_NOT_BOUND")
        material = file_personal.FileInstallation(**note["installation"])
        audit = file_personal.FilePersonal(material, principal_id="operator",
            project_id="public-half-fixture", mode=file_personal.FileMode.RECOVERY
        ).reconcile(note["file_task_id"])
        bound = document["files"][label]
        need(audit["status"] == "DELIVERED" and
              audit["expected_sha256"] == bound["expected_sha256"] == pin(raw) and
              audit["expected_bytes"] == bound["expected_bytes"] == len(raw) and
              audit["receipt"]["actual_sha256"] == pin(raw) and
              audit["receipt"] == bound["receipt"] and
              audit["receipt_sha256"] == bound["receipt_sha256"],
              "FIXED_NATIVE_FILE_RECEIPT_MISMATCH")
        file_tasks.add(note["file_task_id"])
        file_receipts[label] = audit["receipt_sha256"]
    need(len(file_tasks) == 2, "FILE_SEPARATE_APPROVAL_TRACKING_REQUIRED")

    def args(ticket, choice, tid, workspace=originals):
        return ("--root", str(transactions), "--transaction-id", tid,
                "--workspace", str(workspace), "--spec", str(ticket["spec"]),
                "--manifest-sha256", ticket["manifest"], "--preview", str(ticket["preview"]),
                "--preview-sha256", ticket["preview_pin"], "--fixture-sha256", choice)

    def approval_plan(ticket, choice, tid):
        argv = args(ticket, choice, tid)
        plan = parsed(run(launcher, place, "fixture-plan", *argv), "FIXTURE_PLAN", tid)
        expected_source = originals / TARGET
        _, fixed_proposal, fixed_policy = fixture_pins()
        domain = new_profile if choice == new_fixture else old_profile
        expected_intent = dict(profile=TX_PROFILE, root=str(transactions), transaction_id=tid,
            scope=old_profile + ":" + sha([domain, ticket["manifest"],
                ticket["request"]["request_sha256"], ticket["preview_pin"], choice]),
            source_root=str(originals), source=str(expected_source), target=TARGET, symbol=SYMBOL,
            source_sha256=pin(ORIGINAL), proposal_sha256=fixed_proposal, candidate_sha256=pin(CHANGED),
            policy_sha256=fixed_policy, case_count=2, release=False, fixture_profile=old_profile)
        intent_pin = sha(expected_intent)
        need(plan["intent"] == expected_intent and plan["diff"] == DIFF
              and plan["intent_sha256"] == intent_pin
              and plan["apply_sha256"] == pin(canonical(["apply-isolated", intent_pin]))
              and plan["test_sha256"] == pin(canonical(["test-before-and-after", intent_pin]))
              and plan["apply_sha256"] != plan["test_sha256"] and
              plan["intent"]["source_sha256"] == pin(source_body) and
              plan["intent"]["candidate_sha256"] == pin(candidate_body) and
              plan["intent"]["fixture_profile"] == old_profile and
              plan["intent"]["release"] is plan["release"] is False,
              "FIXED_DOMAIN_OR_SEPARATE_APPROVAL_NOT_BOUND")
        return dict(plan, apply_sha256=sha(["apply-isolated", intent_pin]),
                    test_sha256=sha(["test-before-and-after", intent_pin]))

    before = snapshot(transactions)
    new_plan = approval_plan(double, new_fixture, "trial-new")
    cross_old_plan = approval_plan(single, old_fixture, "trial-new")
    old_plan = approval_plan(single, old_fixture, "trial-old")
    cross_new_plan = approval_plan(double, new_fixture, "trial-old")
    for ticket, fixture, domain, plan in ((double, new_fixture, new_profile, new_plan),
                                           (single, old_fixture, old_profile, old_plan)):
        scope_pin = pin(canonical([domain, ticket["manifest"],
                                       ticket["request"]["request_sha256"],
                                       ticket["preview_pin"], fixture]))
        need(plan["intent"]["scope"] == old_profile + ":" + scope_pin,
              "VARIANT_MANIFEST_REQUEST_PREVIEW_SCOPE_NOT_BOUND")
    need(snapshot(transactions) == before and
          cross_old_plan["intent_sha256"] != new_plan["intent_sha256"] and
          cross_new_plan["intent_sha256"] != old_plan["intent_sha256"],
          "PLAN_HAS_EFFECT_OR_CROSS_VARIANT_COLLISION")

    def approve(plan):
        return ("--approve-apply", plan["apply_sha256"], "--approve-test", plan["test_sha256"])

    def direct(action, arr):
        output, error = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(error):
            status = personal_fixture_cli.main([action, *arr])
        return status, json.loads(output.getvalue()), error.getvalue()

    negatives = []
    def no_effect(label, action, arr, *, outer_usage=False):
        state = snapshot(transactions)
        proc = run(launcher, place, action, *arr)
        if outer_usage:
            need(proc.returncode == 2 and not proc.stdout and b"usage:" in proc.stderr,
                 label.upper() + "_OUTER_PARSER_NOT_REFUSED")
        else:
            reply = parsed(proc, "HOLD", label, rc=2)
            need(reply["release"] is False, label.upper() + "_RELEASED")
        with patch.object(patch_transaction, "run_policy",
                          side_effect=AssertionError("fixture negative reached fixed worker")) as worker:
            rc, replay, err = direct(action, arr)
            need(rc == 2 and not err and replay["status"] == "HOLD" and
                  replay["release"] is False and worker.call_count == 0,
                  label.upper() + "_WORKER_OR_RELEASE")
        need(snapshot(transactions) == state and snapshot(originals) == original_scope,
              label.upper() + "_FILES_CHANGED")
        negatives.append(label)

    new_args, old_args = args(double, new_fixture, "trial-new"), args(single, old_fixture, "trial-old")
    swap = lambda plan: ("--approve-apply", plan["test_sha256"],
                         "--approve-test", plan["apply_sha256"])
    no_effect("apply_as_test", "fixture-execute", new_args + swap(new_plan))
    no_effect("duplicate_approval", "fixture-execute",
              new_args + approve(new_plan) + ("--approve-test", new_plan["test_sha256"]))
    no_effect("wrong_apply", "fixture-execute",
              new_args + ("--approve-apply", wrong(new_plan["apply_sha256"]),
                          "--approve-test", new_plan["test_sha256"]))
    no_effect("old_into_new_approvals", "fixture-execute", new_args + approve(cross_old_plan))
    no_effect("new_into_old_approvals", "fixture-execute", old_args + approve(cross_new_plan))
    no_effect("missing_explicit_approval", "fixture-execute", new_args + approve(new_plan)[:2], outer_usage=True)
    no_effect("missing_required_snapshot", "fixture-plan", args(single, new_fixture, "negative"))
    no_effect("unapproved_required_snapshot", "fixture-plan", args(double, old_fixture, "negative"))
    no_effect("old_manifest_on_new", "fixture-plan",
              args(dict(double, manifest=single["manifest"]), new_fixture, "negative"))
    no_effect("new_manifest_on_old", "fixture-plan",
              args(dict(single, manifest=double["manifest"]), old_fixture, "negative"))
    for left, right, choice, name in ((double, single, new_fixture, "old_preview_on_new"),
                                       (single, double, old_fixture, "new_preview_on_old")):
        no_effect(name, "fixture-plan", args(dict(left, preview=right["preview"],
                  preview_pin=right["preview_pin"]), choice, "negative"))
    no_effect("unrecognized_descriptor", "fixture-plan",
              args(double, wrong(new_fixture), "negative"))
    no_effect("wrong_preview_pin", "fixture-plan",
              args(dict(double, preview_pin=wrong(double["preview_pin"])), new_fixture, "negative"))
    stale = place / "tampered-preview.json"
    stale.write_bytes(canonical(dict(preview, symbol="other")))
    no_effect("tampered_preview_with_retained_redigest", "fixture-plan",
              args(dict(double, preview=stale, preview_pin=pin(stale.read_bytes())),
                   new_fixture, "negative"))

    for tag, content in (
        ("spec_missing_required", dict(document, required=[])),
        ("spec_duplicate_required", dict(document, required=[dep_leaf, dep_leaf])),
        ("spec_extra_file", dict(document, files=dict(document["files"], other=document["files"][dep_leaf]))),
        ("spec_wrong_edit_target", dict(document, target=dep_leaf)),
        ("spec_wrong_task", dict(document, task="OTHER FIXTURE TASK")),
    ):
        # Retain the actual original database position; never build another FILE store.
        altered = double["spec"].parent / (tag + ".json")
        altered.write_bytes(canonical(content))
        no_effect(tag, "fixture-plan", args(dict(double, spec=altered), new_fixture, "negative"))

    unexpected_dir = place / "different-dependency"
    unexpected_dir.mkdir()
    wrong_file = unexpected_dir / dep_leaf
    altered_bytes = dep_body.replace(b"only.", b"else.")
    need(altered_bytes != dep_body and len(altered_bytes) == len(dep_body),
          "WRONG_BYTE_FIXTURE_INVALID")
    wrong_file.write_bytes(altered_bytes)
    wrong_asset = capture("wrong-fixed-dependency", dep_args(wrong_file, pin(altered_bytes)))
    no_effect("authoritatively_delivered_wrong_public_dependency", "fixture-plan",
              args(wrong_asset, new_fixture, "negative"))
    for label, dep in (("missing_dep_path", dep_args(place / "missing.py")),
                       ("missing_dep_approval", dep_args(dependency, confirm=False)),
                       ("wrong_retained_dep_pin", dep_args(dependency, wrong(dep_pin)))):
        work, denied = prepare(label, dep)
        need(denied.returncode == 2 and not (work / "edit-spec.json").exists() and
              json.loads(denied.stdout)["authorized_dispatch"] is False,
              label.upper() + "_PRODUCED_A_SPEC")
        negatives.append(label)
    wrong_original_root = place / "wrong-original"
    wrong_original_root.mkdir()
    (wrong_original_root / "logic.py").write_bytes(source_body.replace(b"//", b"**"))
    no_effect("stale_primary_worksite", "fixture-plan",
              args(double, new_fixture, "negative", workspace=wrong_original_root))
    os.link(primary, wrong_original_root / "hardlink-only.py")
    try:
        no_effect("hardlinked_primary_worksite", "fixture-plan", args(double, new_fixture, "negative"))
    finally:
        (wrong_original_root / "hardlink-only.py").unlink()
    cmd = Path(os.environ["SystemRoot"]) / "System32" / "cmd.exe"
    junction = place / "junction-source"
    r = subprocess.run([str(cmd), "/d", "/c", "mklink", "/J", junction.name, originals.name],
                       cwd=place, stdin=subprocess.DEVNULL, capture_output=True, timeout=20)
    need(r.returncode == 0 and junction.is_dir(), "FIXTURE_JUNCTION_CREATION_FAILED")
    try:
        no_effect("reparse_worksite", "fixture-plan",
                  args(double, new_fixture, "negative", workspace=junction))
    finally:
        junction.rmdir()

    intake = snapshot(double["spec"].parent)
    def verified(arr, plan, tid):
        result = parsed(run(launcher, place, "fixture-execute", *arr, *approve(plan)),
                        "VERIFIED", tid)
        folder = transactions / ("tx-" + tid)
        need(Path(result["delivery"]) == folder / "work.py"
              and (folder / "work.py").read_bytes() == candidate_body
              and (folder / "before.bin").read_bytes() == source_body
              and {p.name for p in folder.iterdir()} ==
                  {"active.lock", "state.json", "work.py", "before.bin"} and
              result["baseline"]["status"] == "FAIL" and
              result["result"]["status"] == "PASS" and
              result["baseline"]["passed"] == 1 and result["result"]["passed"] == 2 and
              result["baseline"]["case_count"] == result["result"]["case_count"] == 2 and
              [v["observed"] for v in result["baseline"]["results"]] == [2, 2] and
              [v["observed"] for v in result["result"]["results"]] == [2, 3] and
              result["release"] is False, "FIXED_BASELINE_OR_DELIVERY_SCOPE_MISMATCH")
        _, _, fixed_policy = fixture_pins()
        expect_verdict(result["baseline"], "FAIL", ORIGINAL, [(2, True), (2, False)], fixed_policy)
        expect_verdict(result["result"], "PASS", CHANGED, [(2, True), (3, True)], fixed_policy)
        stable = snapshot(folder)
        status_args = ("--root", str(transactions), "--transaction-id", tid, "--intent-sha256")
        later = parsed(run(launcher, place, "fixture-status", *status_args,
                              plan["intent_sha256"]), "VERIFIED", tid)
        need(later == result and snapshot(folder) == stable,
              "FRESH_PROCESS_STATUS_CHANGED_TRANSACTION")
        with patch.object(patch_transaction, "run_policy",
                          side_effect=AssertionError("reentered worker")) as worker:
            rc, replay, err = direct("fixture-execute", arr + approve(plan))
            need(rc == 0 and replay == result and not err and worker.call_count == 0 and
                  snapshot(folder) == stable, "REENTRY_REPLAYED_OR_MODIFIED")
        return status_args

    status_new = verified(new_args, new_plan, "trial-new")
    status_old = verified(old_args, old_plan, "trial-old")
    no_effect("old_intent_on_new", "fixture-status",
              status_new + (cross_old_plan["intent_sha256"],))
    no_effect("new_intent_on_old", "fixture-status",
              status_old + (cross_new_plan["intent_sha256"],))
    no_effect("old_intent_recover_new", "fixture-recover",
              status_new + (cross_old_plan["intent_sha256"],))
    no_effect("new_intent_recover_old", "fixture-recover",
              status_old + (cross_new_plan["intent_sha256"],))

    bad_plan = approval_plan(double, new_fixture, "trial-unknown")
    bad_args = args(double, new_fixture, "trial-unknown")
    with patch.object(patch_transaction, "run_policy",
                      side_effect=OSError("synthetic unknown fixed worker result")) as worker:
        rc, unavailable, err = direct("fixture-execute", bad_args + approve(bad_plan))
        need(rc == 2 and unavailable["status"] == "HOLD" and not err and
              unavailable["release"] is False and worker.call_count == 1 and
              unavailable["delivery"] is None, "UNKNOWN_WORKER_RESULT_NOT_CONSERVATIVE")
    faults = transactions / "tx-trial-unknown"
    fault_state = snapshot(faults)
    need((faults / "work.py").read_bytes() == source_body, "UNKNOWN_NOT_RESTORED")
    no_effect("unknown_result_never_reapplied", "fixture-execute", bad_args + approve(bad_plan))
    need(snapshot(faults) == fault_state and snapshot(originals) == original_scope and
          snapshot(double["spec"].parent) == intake, "FIXTURE_TRIAL_CHANGED_ORIGINAL_OR_INTAKE")
    return {"status": "INSTALLED_PUBLIC_HALF_DEPENDENCY_TRIAL_PASS",
            "fixture_sha256": new_fixture, "manifest_sha256": double["manifest"],
            "request_sha256": preview["request_sha256"], "preview_sha256": double["preview_pin"],
            "intent_sha256": new_plan["intent_sha256"], "FILE_receipt_sha256": file_receipts,
            "original_sha256": pin(source_body), "isolated_copy_sha256": pin(candidate_body),
            "dependency_sha256": dep_pin, "baseline_pass": "1/2", "candidate_pass": "2/2",
            "legacy_single_fixture_pass": True, "negative_checks": negatives,
            "release": False, "owner_machine": "not_run", "formal_acceptance": False}



def main(installed, scratch, commit, bundle_pin):
    need(os.name == "nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
         and not ctypes.windll.shell32.IsUserAnAdmin(), "WINDOWS_STANDARD_HARNESS_REQUIRED")
    need(re.fullmatch(r"[a-f0-9]{40}", commit) and re.fullmatch(r"[a-f0-9]{64}", bundle_pin),
         "INVALID_CI_PROVENANCE")
    installed, scratch = Path(installed).resolve(strict=True), Path(scratch).resolve(strict=True)
    receipt = exact_json((installed / "bundle-manifest.json").read_bytes())
    source_record = exact_json((installed / "SOURCE-PROVENANCE.json").read_bytes())
    need(receipt["sha256"] == bundle_pin and receipt["status"] == "FILES_INSTALLED_NOT_EXECUTED"
         and receipt["workspace_relative_path"] == installed.name
         and source_record["candidate_commit"] == commit, "MISMATCHED_INSTALL_PROVENANCE")
    with TemporaryDirectory(prefix="half-required-", dir=scratch) as item:
        private = Path(item).resolve()
        need(not private.is_relative_to(installed) and not installed.is_relative_to(private),
             "INSTALL_AND_TEST_DIRECTORIES_OVERLAP")
        return dict(_public_half_required(installed, installed / "preview" / "launch.py", private),
                    candidate_commit=commit, bundle_sha256=bundle_pin,
                    proof_scope="ordinary_windows_CI_public_synthetic_only")


if __name__ == "__main__":
    try:
        value = main(*sys.argv[1:])
    except (OSError, TypeError, ValueError, KeyError, RuntimeError, subprocess.TimeoutExpired) as exc:
        detail = exc.args[0] if isinstance(exc, RuntimeError) and exc.args else None
        reason = detail if isinstance(detail, str) and re.fullmatch(r"[A-Z_]{4,80}", detail) else "WITNESS_UNAVAILABLE"
        print(json.dumps({"status": "HOLD", "reason": reason}, sort_keys=True))
        raise SystemExit(2)
    print(json.dumps(value, sort_keys=True))
