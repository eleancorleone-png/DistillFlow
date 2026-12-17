"""Check the installed, fixed two-snapshot public half transaction on Windows."""
import ctypes
import json
import os
from pathlib import Path
import re
import stat
import traceback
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
    advice = _selected_prior_advice(stage, launcher, root, place, originals, transactions,
                                    single, double, old_fixture, new_fixture, old_plan,
                                    new_plan, bad_plan, args)
    return {"status": "INSTALLED_PUBLIC_HALF_DEPENDENCY_TRIAL_PASS",
            "prior_fixture_advice": advice,
            "fixture_sha256": new_fixture, "manifest_sha256": double["manifest"],
            "request_sha256": preview["request_sha256"], "preview_sha256": double["preview_pin"],
            "intent_sha256": new_plan["intent_sha256"], "FILE_receipt_sha256": file_receipts,
            "original_sha256": pin(source_body), "isolated_copy_sha256": pin(candidate_body),
            "dependency_sha256": dep_pin, "baseline_pass": "1/2", "candidate_pass": "2/2",
            "legacy_single_fixture_pass": True, "negative_checks": negatives,
            "release": False, "owner_machine": "not_run", "formal_acceptance": False}



def _selected_prior_advice(stage, launcher, root, place, originals, transactions,
                           single, double, old_fixture, new_fixture, old_plan,
                           new_plan, bad_plan, args):
    """Share 016's actual trials; the retained intent pins predate execution."""
    from contextlib import ExitStack, redirect_stderr, redirect_stdout
    import io
    from unittest.mock import patch

    from distillflow import code_edit, file_personal, patch_transaction as txn
    from distillflow import personal_fixture_cli as fixture

    for module in (code_edit, file_personal, txn, fixture):
        leaf = module.__name__.rsplit(".", 1)[1] + ".py"
        need(Path(module.__file__).resolve(strict=True) == stage / "distillflow" / leaf,
             "PRIOR_WITNESS_IMPORT_NOT_INSTALLED")

    want = dict(status="FIXTURE_ADVICE", advice="REVIEW_EXISTING_RESULT_FIRST", release=False)
    hold_reasons = {"ARGUMENTS", "CHECK_SCOPE_PINS_OR_STATE"}
    counts = {"fixed_positive": 0, "ordinary_plan": 0, "refused": []}
    primary_before = snapshot(originals)
    installed_before = snapshot(stage)

    # Preserve and compare exact values, not an after-the-fact hash of the
    # journal or fixture-status response. These pins were retained before real
    # 016 execution and live only in this witness, outside the transaction root.
    old_pin, new_pin = old_plan["intent_sha256"], new_plan["intent_sha256"]
    unknown_pin = bad_plan["intent_sha256"]

    def selector(tid, pin):
        return ("--prior-transaction-id", tid, "--prior-intent-sha256", pin)

    def decode_result(result, rc, expected):
        status, out, err = result
        need(status == rc and bool(out) != bool(err), "PRIOR_OUTPUT_SHAPE")
        raw = out or err
        need(len(raw.splitlines()) == 1, "PRIOR_OUTPUT_MULTIPLE_LINES")
        reply = exact_json(raw)
        if expected == "ordinary":
            need(not err and reply["status"] == "FIXTURE_PLAN" and reply["release"] is False
                 and {"intent", "intent_sha256", "apply_sha256", "test_sha256"}.issubset(reply),
                 "PRIOR_COMPATIBILITY_PLAN_CHANGED")
        elif expected == "advice":
            need(not err and reply == want and reply["release"] is False,
                 "PRIOR_ADVICE_NOT_FIXED_OR_EXPOSED_APPROVAL")
        else:
            need(set(reply) == {"status", "reason", "release"} and reply["status"] == "HOLD"
                 and reply["reason"] in hold_reasons and reply["release"] is False,
                 "PRIOR_REFUSAL_UNSAFE_OR_ECHOED")
        return reply

    def fixture_snapshot(directory):
        # The dangling-junction refusal must not make the witness itself
        # follow a reparse point. Record its entry, not the target directory.
        result = {}
        pending = [directory]
        while pending:
            parent = pending.pop()
            for child in parent.iterdir():
                meta = child.lstat()
                name = child.relative_to(directory).as_posix()
                if getattr(meta, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                    result[name] = ("reparse", os.readlink(child), meta.st_mtime_ns)
                elif stat.S_ISDIR(meta.st_mode):
                    result[name] = None
                    pending.append(child)
                elif stat.S_ISREG(meta.st_mode):
                    result[name] = (child.read_bytes(), meta.st_mtime_ns)
                else:
                    raise RuntimeError("PRIOR_WITNESS_UNKNOWN_FILE_KIND")
        return result

    def compare(label, av, *, expected="hold", action="fixture-plan", busy=None):
        # The old native lock is temporarily unopened to compare snapshots;
        # while locked its handle deliberately denies even reads to others.
        baseline = fixture_snapshot(root)
        rc = 2 if expected == "hold" else 0
        with ExitStack() as obstruction:
            if busy is not None:
                obstruction.enter_context(txn._lock(busy))
            result = run(launcher, place, action, *av)
            actual = decode_result((result.returncode, result.stdout, result.stderr), rc, expected)
            # In-process installed guard complements separate real launcher
            # observations. This is not system-level process/effect telemetry.
            with ExitStack() as guards:
                forbidden = []
                for module, attr in ((txn, "execute"), (txn, "recover"), (txn, "run_policy"),
                                     (txn, "_persist"), (file_personal.FilePersonal, "approve_new"),
                                     (file_personal.FilePersonal, "deliver"),
                                     (code_edit.CodeEdit, "generate")):
                    forbidden.append(guards.enter_context(patch.object(
                        module, attr, side_effect=AssertionError("unexpected fixture effect"))))
                output, error = io.StringIO(), io.StringIO()
                with redirect_stdout(output), redirect_stderr(error):
                    direct_rc = fixture.main([action, *av])
                same = decode_result((direct_rc, output.getvalue().encode(),
                                      error.getvalue().encode()), rc, expected)
                need(all(item.call_count == 0 for item in forbidden), "PRIOR_CALLED_EFFECT_ENTRYPOINT")
                if expected != "hold":
                    need(same == actual, "PRIOR_DIRECT_AND_LAUNCHER_DISAGREED")
        need(fixture_snapshot(root) == baseline, "PRIOR_MUTATED_FIXTURE_OR_TRANSACTION")
        if expected == "hold":
            counts["refused"].append(label)
        elif expected == "ordinary":
            counts["ordinary_plan"] += 1
        else:
            counts["fixed_positive"] += 1
        return actual

    a_new = args(double, new_fixture, "next-new")
    a_old = args(single, old_fixture, "next-old")
    choose_new = selector("trial-new", new_pin)
    choose_old = selector("trial-old", old_pin)
    for tag, av, selection in (("new", a_new, choose_new), ("old", a_old, choose_old)):
        compare(tag + "_compat", av, expected="ordinary")
        compare(tag + "_exact", av + selection, expected="advice")
        compare(tag + "_wrong_prior_pin", av + (selection[0], selection[1], selection[2],
                                             wrong(selection[3])))

    compare("casefold_old_new_alias", args(double, new_fixture, "TRIAL-NEW") + choose_new)
    compare("same_old_new_id", args(double, new_fixture, "trial-new") + choose_new)
    compare("unknown_prior", a_new + selector("trial-unknown", unknown_pin))
    compare("new_to_old_cross_variant", a_old + choose_new)
    compare("old_to_new_cross_variant", a_new + choose_old)
    compare("id_missing_digest", a_new + choose_new[:2])
    compare("digest_missing_id", a_new + choose_new[2:])
    compare("duplicate_id", a_new + choose_new + ("--prior-transaction-id", "trial-old"))
    compare("duplicate_pin", a_new + choose_new + ("--prior-intent-sha256", new_pin))
    compare("abbreviation", a_new + ("--prior-transaction", "WITNESS_017_NO_ECHO", *choose_new[2:]))
    compare("invalid_prior_value", a_new + selector("WITNESS_017_NO_ECHO?", new_pin))
    compare("invalid_prior_digest", a_new + selector("trial-new", "WITNESS_017_NO_ECHO"))
    compare("selected_wrong_manifest",
            args(dict(double, manifest=single["manifest"]), new_fixture, "next-new") + choose_new)
    compare("selected_wrong_preview",
            args(dict(double, preview=single["preview"], preview_pin=single["preview_pin"]),
                 new_fixture, "next-new") + choose_new)

    other = place / "other-private-root"
    other.mkdir()
    compare("wrong_private_root", (a_new[0], str(other), *a_new[2:]) + choose_new)
    occupied = transactions / "tx-next-new"
    occupied.mkdir()
    try:
        compare("occupied_new_id", a_new + choose_new)
    finally:
        occupied.rmdir()
    occupied.write_bytes(b"public non-transaction marker\n")
    try:
        compare("occupied_new_file", a_new + choose_new)
    finally:
        occupied.unlink()
    cmd = Path(os.environ["SystemRoot"]) / "System32" / "cmd.exe"
    origin = place / "junction-target-017"
    origin.mkdir()
    joined = subprocess.run([str(cmd), "/d", "/c", "mklink", "/J", str(occupied), str(origin)],
                            cwd=place, stdin=subprocess.DEVNULL, capture_output=True, timeout=20)
    need(joined.returncode == 0 and occupied.is_dir(), "PRIOR_NEW_JUNCTION_SETUP")
    origin.rmdir()
    try:
        compare("dangling_reparse_at_new_id", a_new + choose_new)
    finally:
        occupied.rmdir()
    for unsupported in ("fixture-status", "fixture-recover"):
        compare("selector_unavailable_on_" + unsupported,
                ("--root", str(transactions), "--transaction-id", "trial-new",
                 "--intent-sha256", new_pin) + choose_new, action=unsupported)
    existing_plan = compare("prior_execute_negative_seed", a_new, expected="ordinary")
    compare("selector_unavailable_on_execute",
            a_new + ("--approve-apply", existing_plan["apply_sha256"],
                     "--approve-test", existing_plan["test_sha256"]) + choose_new,
            action="fixture-execute")

    prior = transactions / "tx-trial-new"
    compare("prior_native_busy", a_new + choose_new, busy=prior)
    copy = prior / "work.py"
    unmodified = copy.read_bytes()
    copy.write_bytes(unmodified + b"# controlled synthetic copy drift\n")
    try:
        compare("prior_copy_drift", a_new + choose_new)
    finally:
        copy.write_bytes(unmodified)

    # Explicit reviewer fault fixtures: round-trip a structurally valid journal
    # after changing one fixed verdict field, while retaining the original
    # outside intent pin. This is not new authority or custody, and intentionally
    # does not claim to defeat malicious replacement at the same trust level.
    journal = prior / "state.json"
    before = journal.read_bytes()
    for tag, verdict, change in (
        ("prior_baseline_wrong_observation", "baseline",
         lambda v: v["results"][1].__setitem__("observed", 1)),
        ("prior_candidate_wrong_order", "result", lambda v: v["results"].reverse()),
        ("prior_candidate_numeric_type", "result",
         lambda v: v["results"][0].__setitem__("observed", 2.0)),
        ("prior_baseline_count_type", "baseline", lambda v: v.__setitem__("passed", True)),
    ):
        holder, _ = exact_json(before)
        change(holder[verdict])
        payload = json.dumps([holder, sha(holder)], ensure_ascii=False, sort_keys=True,
                             separators=(",", ":"), allow_nan=False).encode("utf-8")
        try:
            journal.write_bytes(payload)
            compare(tag, a_new + choose_new)
        finally:
            journal.write_bytes(before)

    # Native ongoing observation other than lock busy: stage remains intact;
    # the trusted test fixture temporarily changes only its recorded phase.
    holder, _ = exact_json(before)
    holder["phase"] = "TESTING"
    edited = json.dumps([holder, sha(holder)], ensure_ascii=False, sort_keys=True,
                        separators=(",", ":"), allow_nan=False).encode("utf-8")
    try:
        journal.write_bytes(edited)
        compare("prior_nonterminal", a_new + choose_new)
    finally:
        journal.write_bytes(before)
    compare("restored_exact_prior_after_controls", a_new + choose_new, expected="advice")
    need(snapshot(originals) == primary_before and snapshot(stage) == installed_before
         and copy.read_bytes() == unmodified and journal.read_bytes() == before,
         "PRIOR_CONTROL_DID_NOT_RESTORE_AUTHORED_CHANGES")
    return {"status": "INSTALLED_SELECTED_PRIOR_FIXTURE_ADVICE_PASS",
            "ordinary_plan_count": counts["ordinary_plan"],
            "fixed_advice_count": counts["fixed_positive"],
            "opaque_hold_cases": counts["refused"],
            "retained_original_intent_pins_only": True,
            "full_readonly_snapshots": True,
            "installed_direct_effect_entrypoint_calls": 0,
            "system_process_telemetry": "not_measured", "formal_acceptance": False}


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
    except Exception as exc:
        detail = exc.args[0] if type(exc) is RuntimeError and exc.args else None
        if isinstance(detail, str) and re.fullmatch(r"[A-Z][A-Z_0-9]{3,79}", detail):
            reason = detail
        else:
            category = {
                FileNotFoundError: "FILE_NOT_FOUND", PermissionError: "PERMISSION",
                OSError: "OS", TypeError: "TYPE", KeyError: "KEY", ValueError: "VALUE",
                NameError: "NAME", AttributeError: "ATTRIBUTE", subprocess.TimeoutExpired: "TIMEOUT",
            }.get(type(exc), "OTHER")
            # Line number only from the test-owned stack frame. Never emit
            # file paths, caught values, environment data or tracebacks.
            line = next((frame.lineno for frame in reversed(traceback.extract_tb(exc.__traceback__))
                         if frame.filename == __file__), 0)
            reason = f"WITNESS_{category}_LINE_{line}"
        print(json.dumps({"status": "HOLD", "reason": reason}, sort_keys=True))
        raise SystemExit(2)
    print(json.dumps(value, sort_keys=True))
