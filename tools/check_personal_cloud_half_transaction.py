"""Installed Windows public half transaction and Linux portable policy checks.

Call only after the ordinary-user harness verifies the installation. The
independent Windows launcher checks run before any direct package imports.
"""
import ctypes
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory


PROFILE = "DF.W07.PUBLIC-HALF.FIXTURE/1"
TX_PROFILE = "DF.W07.PATCH.ISOLATED/1"
PROJECT = "public-half-fixture"
TARGET = "logic.py"
SYMBOL = "half"
TASK = "Round odd values up."
ORIGINAL = b"def half(n):\n    return n // 2\n"
CHANGED = b"def half(n):\n    return (n + 1) // 2\n"
DIFF = ("--- a/logic.py\n+++ b/logic.py\n@@ -1,2 +1,2 @@\n def half(n):\n"
        "-    return n // 2\n+    return (n + 1) // 2")
POLICY = {"symbol": SYMBOL, "timeout_ms": 5000,
          "cases": [{"args": [4], "expected": 2}, {"args": [5], "expected": 3}]}
ID = "installed-half"
RUNTIME = {"SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA"}


def pin(blob):
    return sha256(blob).hexdigest()


def wire(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def sha(obj):
    return pin(wire(obj))


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def wrong(value):
    return ("0" if value[0] != "0" else "1") + value[1:]


def exact_json(raw):
    def unique(pairs):
        out = {}
        for key, value in pairs:
            need(key not in out, "DUPLICATE_RECEIPT_KEY")
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=unique)


def same_path(raw, path):
    actual = Path(raw)
    return actual.is_absolute() and actual.resolve(strict=True) == path


def snapshot(root):
    # Ignore last-access timestamps; status is necessarily allowed to read.
    return {p.relative_to(root).as_posix():
            (p.read_bytes(), p.stat().st_mtime_ns) if p.is_file() else None
            for p in root.rglob("*")}


def run(launcher, cwd, action, *args):
    return subprocess.run(
        [sys.executable, "-I", "-B", "-S", str(launcher), action, *map(str, args)], cwd=cwd,
        stdin=subprocess.DEVNULL, capture_output=True, timeout=25, check=False,
        env={k: v for k, v in os.environ.items() if k.upper() in RUNTIME},
    )


def report(result, status, reason):
    need(result.returncode == 0, reason)
    out = exact_json(result.stdout)
    need(out.get("status") == status, reason)
    return out


def fixture_pins():
    fixture = dict(profile=PROFILE, project_id=PROJECT, task=TASK, target=TARGET, symbol=SYMBOL,
                   source_utf8=ORIGINAL.decode(), candidate_utf8=CHANGED.decode(), policy=POLICY)
    fixture_sha = sha(fixture)
    proposal = dict(profile=PROFILE, status="SYNTHETIC_FIXTURE", decision="FIXED_PUBLIC_FIXTURE",
                    fixture_sha256=fixture_sha, target=TARGET, symbol=SYMBOL, diff=DIFF,
                    source_sha256=pin(ORIGINAL), proposed_sha256=pin(CHANGED),
                    proposed_utf8=CHANGED.decode())
    return fixture_sha, sha(proposal), pin(b"DF.W07.PATCH.INTEGER-TEST/1\x00" + wire(POLICY))


def approvals(*, project, source, sandbox, manifest, request, preview):
    fixture, proposal, policy = fixture_pins()
    scope = PROFILE + ":" + sha([PROFILE, manifest, request, preview, fixture])
    values = dict(profile=TX_PROFILE, root=str(sandbox), transaction_id=ID, scope=scope,
                  source_root=str(project), source=str(source), target=TARGET, symbol=SYMBOL,
                  source_sha256=pin(ORIGINAL), proposal_sha256=proposal, candidate_sha256=pin(CHANGED),
                  policy_sha256=policy, case_count=2, release=False, fixture_profile=PROFILE)
    intent = sha(values)
    return values, intent, sha(["apply-isolated", intent]), sha(["test-before-and-after", intent])


def expect_verdict(data, status, source, expected, policy):
    fields = {"status", "policy_sha256", "source_sha256", "case_count", "passed", "failed", "results"}
    need(type(data) is dict and data.keys() == fields and data.get("status") == status
         and data.get("policy_sha256") == policy and data.get("source_sha256") == pin(source)
         and type(data.get("case_count")) is int and data["case_count"] == 2
         and type(data.get("passed")) is int and type(data.get("failed")) is int
         and data.get("results") == [{"observed": v, "passed": ok} for v, ok in expected]
         and data.get("passed") == sum(ok for _, ok in expected)
         and data.get("failed") == 2 - sum(ok for _, ok in expected), "VERDICT_SCOPE_OR_RESULTS")
    need(all(type(row["observed"]) is int and type(row["passed"]) is bool
             for row in data["results"]), "VERDICT_TYPES")
    return {k: data[k] for k in ("status", "source_sha256", "case_count", "passed", "failed", "results")}


def installed_modules(installed):
    # Like the launcher, import only from the verified installed package.
    from importlib.util import module_from_spec, spec_from_file_location
    package = installed / "distillflow"
    spec = spec_from_file_location("distillflow", package / "__init__.py",
                                   submodule_search_locations=[str(package)])
    need("distillflow" not in sys.modules and spec is not None and spec.loader is not None,
         "EXPECTED_FRESH_INSTALLED_IMPORT")
    module = module_from_spec(spec)
    sys.modules["distillflow"] = module
    spec.loader.exec_module(module)
    from distillflow import patch_transaction as tx, patch_test_policy as policy
    cli = None
    if os.name == "nt":
        from distillflow import personal_fixture_cli as cli
    for item in (tx, policy, cli):
        if item is None:
            continue
        leaf = item.__name__.split(".")[-1] + ".py"
        need(Path(item.__file__).resolve(strict=True) == package / leaf, "UNEXPECTED_IMPORT_ORIGIN")
    return tx, policy, cli


def faults(before, after):
    # Only detached data. Preserve bindings and counts except in explicit
    # controls. The mixed-but-different baseline still agrees with its labels.
    def last(report, value):
        first, second = report["results"]
        return dict(report, results=[first, dict(second, observed=value)])

    return {
        "baseline_contradiction": (last(before, 3), after),
        "baseline_other_failure": (last(before, 9), after),
        "candidate_contradiction": (before, last(after, 2)),
        "wrong_order": (before, dict(after, results=after["results"][::-1])),
        "missing_case": (before, dict(after, results=after["results"][:1])),
        "float_observation": (before, last(after, 3.0)),
        "bool_count": (dict(before, passed=True), after),
        "wrong_source": (before, dict(after, source_sha256=pin(ORIGINAL))),
        "wrong_policy": (dict(before, policy_sha256=wrong(before["policy_sha256"])), after),
        "unknown": (before, dict(after, status="UNKNOWN")),
    }


def check_terminals(root, launcher, common, row, policy_pin):
    # Separate real launcher observations from installed in-process guards.
    # Never replace the positive journal, even temporarily. Each generated
    # control is private to this invocation and gets its own root and pins.
    import io
    from contextlib import ExitStack, redirect_stderr, redirect_stdout
    from unittest.mock import patch

    tx, policy, cli = installed_modules(launcher.parent.parent)
    project = root / "source"
    before = snapshot(root)

    def direct(action, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = cli.main([action, *map(str, argv)])
        need(not err.getvalue(), "UNEXPECTED_DIRECT_ERROR")
        return rc, exact_json(out.getvalue())

    def scope(sandbox):
        args = list(common)
        args[args.index("--root") + 1] = sandbox
        expected, intent, apply, test = approvals(
            project=project, source=project / TARGET, sandbox=sandbox,
            manifest=args[args.index("--manifest-sha256") + 1],
            request=pin(exact_json((root / "preview.json").read_bytes())["request_utf8"].encode()),
            preview=args[args.index("--preview-sha256") + 1])
        ref = ("--root", sandbox, "--transaction-id", ID, "--intent-sha256", intent)
        execute = (*args, "--approve-apply", apply, "--approve-test", test)
        return expected, intent, (("fixture-status", ref), ("fixture-recover", ref),
                                  ("fixture-execute", execute))

    def terminal(actions, expected, rc, *, fresh):
        unchanged = snapshot(root)
        for action, argv in actions:
            if fresh:
                result = run(launcher, root, action, *argv)
                need(result.returncode == rc and not result.stderr
                     and wire(exact_json(result.stdout)) == wire(expected)
                     and snapshot(root) == unchanged, "LAUNCHER_TERMINAL_MISMATCH")
            with ExitStack() as stack:
                blocked = [stack.enter_context(patch.object(module, name,
                           side_effect=AssertionError("unexpected effect")))
                           for module, name in ((tx, "_run"), (tx, "_persist"), (tx, "_move"),
                                                (tx, "_restore"), (tx, "run_policy"),
                                                (policy, "run_policy"), (subprocess, "Popen"))]
                verdict = stack.enter_context(patch.object(tx, "_verdict", wraps=tx._verdict))
                code, reply = direct(action, argv)
                need((expected["restored"] or verdict.called) and not any(mock.called for mock in blocked)
                     and code == rc and wire(reply) == wire(expected)
                     and snapshot(root) == unchanged, "DIRECT_TERMINAL_EFFECT_OR_MISMATCH")

    terminal(scope(root / "tx")[2], row, 0, fresh=False)
    controls = faults(row["baseline"], row["result"])
    for name, (baseline, result) in controls.items():
        sandbox = root / name
        sandbox.mkdir()
        fixed, intent, actions = scope(sandbox)
        folder = sandbox / ("tx-" + ID)
        folder.mkdir()
        (folder / "active.lock").touch(exist_ok=False)
        (folder / "work.py").write_bytes(CHANGED)
        (folder / "before.bin").write_bytes(ORIGINAL)
        state = dict(intent=fixed, baseline=baseline, result=result, restored=False,
                     reason="FIXED_POLICY_PASS", phase="VERIFIED")
        (folder / "state.json").write_bytes(wire([state, sha(state)]))
        hold = dict(status="HOLD", reason="BUSY_MISSING_OR_CONFLICT", transaction_id=ID,
                    intent_sha256=intent, baseline=None, result=None, restored=False,
                    delivery=None, release=False)
        terminal(actions, hold, 2, fresh=True)

    # First decisions: perturb only the detached output of a real bounded
    # worker, never its policy, source, or executor and never the installed files.
    armed = {}
    for name, target in (("baseline_contradiction", ORIGINAL), ("candidate_contradiction", CHANGED)):
        sandbox = root / ("first_" + name)
        sandbox.mkdir()
        _, intent, actions = scope(sandbox)
        seen = []

        def observe(source, policy_data, *, expected_policy_sha256):
            report = policy.run_policy(source, policy_data, expected_policy_sha256=expected_policy_sha256)
            expected = row["baseline" if source == ORIGINAL else "result"]
            need(wire(report) == wire(expected) and report["policy_sha256"] == policy_pin,
                 "UNEXPECTED_WORKER_REPORT")
            seen.append(source)
            if source == target:
                changed = [dict(case) for case in report["results"]]
                changed[1]["observed"] = 3 if source == ORIGINAL else 2
                return dict(report, results=changed)
            return report

        with patch.object(tx, "run_policy", side_effect=observe) as worker:
            rc, held = direct(*actions[-1])
        expected_sources = [ORIGINAL] if target == ORIGINAL else [ORIGINAL, CHANGED]
        folder = sandbox / ("tx-" + ID)
        need(rc == 2 and held["status"] == "HOLD" and held["intent_sha256"] == intent
             and held["restored"] is True and held["delivery"] is None and held["release"] is False
             and (folder / "work.py").read_bytes() == ORIGINAL
             and worker.call_count == len(expected_sources) and seen == expected_sources,
             "FIRST_DECISION_NOT_COMPENSATED_HOLD")
        terminal(actions, held, 2, fresh=False)
        armed[name] = worker.call_count

    after = snapshot(root)
    need(all(key in after and after[key] == value for key, value in before.items())
         and snapshot(project) == {TARGET: before["source/" + TARGET]}, "POSITIVE_FIXTURE_DRIFT")
    return {"invalid_verified_holds": list(controls), "first_hold_policy_calls": armed,
            "terminal_actions": ["fixture-status", "fixture-recover", "fixture-execute"],
            "direct_terminal_effect_calls": 0, "formal_acceptance": False}


def portable(evidence, installed, scratch):
    # Installed policy and verifier only. No Windows FILE or transaction claim.
    tx, policy, _ = installed_modules(installed)
    intent, *_ = approvals(project=scratch, source=scratch / TARGET, sandbox=scratch / "tx",
                           manifest=pin(b"manifest"), request=pin(b"request"), preview=pin(b"preview"))
    policy_pin = intent["policy_sha256"]
    before, after = (policy.run_policy(source, POLICY, expected_policy_sha256=policy_pin)
                     for source in (ORIGINAL, CHANGED))
    baseline = expect_verdict(before, "FAIL", ORIGINAL, [(2, True), (2, False)], policy_pin)
    result = expect_verdict(after, "PASS", CHANGED, [(2, True), (3, True)], policy_pin)

    def verified(left, right):
        return tx._verdict(left, intent, baseline=True) and tx._verdict(right, intent, baseline=False)

    need(verified(before, after), "PORTABLE_POLICY_NOT_VERIFIED")
    controls = faults(before, after)
    for left, right in controls.values():
        try:
            accepted = verified(left, right)
        except ValueError:
            continue
        need(not accepted, "PORTABLE_CONTRADICTION_ACCEPTED")
    evidence.update(phase="complete", status="INSTALLED_PORTABLE_HALF_DECISION_PASS", linux_nonroot=True,
                    windows_transaction="not_run", baseline=baseline, candidate=result,
                    rejected_pairs=list(controls), release=False)


def exercise(root, launcher, evidence):
    project, sandbox, intake = (root / name for name in ("source", "tx", "intake"))
    project.mkdir()
    sandbox.mkdir()
    source = project / TARGET
    with source.open("xb") as f:
        f.write(ORIGINAL)
    source_before = snapshot(project)

    evidence["phase"] = "half-prepare"
    prepared = report(run(launcher, root, "prepare", "--source", source, "--sha256", pin(ORIGINAL),
                          "--length", len(ORIGINAL), "--project", PROJECT, "--symbol", SYMBOL,
                          "--task", TASK, "--work", intake, "--approve-local-snapshot"),
                      "PREPARED", "HALF_PREPARE_FAILED")
    manifest = prepared["manifest_sha256"]
    spec = intake / "edit-spec.json"
    need(same_path(prepared["spec"], spec) and re.fullmatch(r"[a-f0-9]{64}", manifest)
         and prepared.get("authorized_dispatch") is False, "HALF_PREPARE_SCOPE")
    need(snapshot(project) == source_before, "PREPARE_CHANGED_ORIGINAL")

    evidence["phase"] = "half-preview"
    artifact = root / "preview.json"
    preview = report(run(launcher, root, "preview", "--spec", spec, "--manifest-sha256", manifest,
                         "--out", artifact), "PREVIEW", "HALF_PREVIEW_FAILED")
    artifact_raw = artifact.read_bytes()
    body = exact_json(artifact_raw)
    preview_sha = pin(artifact_raw)
    request_sha = pin(body["request_utf8"].encode())
    need(preview["artifact_sha256"] == preview_sha
         and body["request_sha256"] == preview["request_sha256"] == request_sha
         and body["status"] == "PREVIEW" and body["manifest_sha256"] == manifest
         and body["source_sha256"] == pin(ORIGINAL) and body["target"] == TARGET
         and body["symbol"] == SYMBOL, "HALF_PREVIEW_SCOPE")

    evidence["phase"] = "half-plan"
    # The external fixture operator derives both approvals before reading
    # the product's plan. Only the independently computed inputs go to execute.
    fixture_sha, _proposal, policy = fixture_pins()
    expected, intent, apply, test = approvals(project=project, source=source, sandbox=sandbox,
                                               manifest=manifest, request=request_sha, preview=preview_sha)
    common = ("--root", sandbox, "--workspace", project, "--transaction-id", ID,
              "--spec", spec, "--manifest-sha256", manifest, "--preview", artifact,
              "--preview-sha256", preview_sha, "--fixture-sha256", fixture_sha)
    untampered = snapshot(root)
    plan = report(run(launcher, root, "fixture-plan", *common), "FIXTURE_PLAN", "HALF_PLAN_FAILED")
    need(plan["diff"] == DIFF and wire(plan["intent"]) == wire(expected) and plan["release"] is False
         and plan["intent_sha256"] == intent and plan["apply_sha256"] == apply
         and plan["test_sha256"] == test and apply != test, "PLAN_NOT_INDEPENDENT_EXPECTATION")
    need(snapshot(root) == untampered and not list(sandbox.iterdir()), "PLAN_WROTE_FILES")
    approved = ("--approve-apply", apply, "--approve-test", test)

    def altered(flag, replacement):
        args = list(common)
        args[args.index(flag) + 1] = replacement
        return tuple(args)

    def refuse(label, argv):
        before = snapshot(root)
        denied = run(launcher, root, "fixture-execute", *argv)
        need(denied.returncode != 0 and snapshot(root) == before and not list(sandbox.iterdir())
             and not any(status in denied.stdout or status in denied.stderr
                         for status in (b'"VERIFIED"', b'"PROPOSAL_READY"')), label)
        evidence["refusals_without_transaction"].append(label)

    evidence["phase"] = "half-negative-controls"
    evidence["refusals_without_transaction"] = []
    refuse("MISSING_BOTH_APPROVALS", common)
    refuse("MISSING_APPLY_APPROVAL", common + approved[2:])
    refuse("MISSING_TEST_APPROVAL", common + approved[:2])
    refuse("WRONG_APPLY_APPROVAL", common + ("--approve-apply", wrong(apply), *approved[2:]))
    refuse("WRONG_TEST_APPROVAL", common + (*approved[:2], "--approve-test", wrong(test)))
    refuse("SWAPPED_APPROVALS", common + ("--approve-apply", test, "--approve-test", apply))
    refuse("WRONG_FIXTURE_PIN", altered("--fixture-sha256", wrong(fixture_sha)) + approved)
    refuse("WRONG_PREVIEW_PIN", altered("--preview-sha256", wrong(preview_sha)) + approved)
    refuse("WRONG_MANIFEST", altered("--manifest-sha256", wrong(manifest)) + approved)
    refuse("OUT_OF_SCOPE_ID", altered("--transaction-id", "../outside") + approved)
    refuse("OVERLAPPING_SANDBOX", altered("--root", project) + approved)
    refuse("CALLER_CODE_PATH_REJECTED", common + approved + ("--candidate", source))
    # Digest-valid but semantically altered request, with fresh independent
    # transaction approvals for those tampered bytes. No old-approval shortcut.
    tampered = root / "tampered.json"
    changed_request = body["request_utf8"].replace(TASK, "Round odd values down.", 1)
    need(changed_request != body["request_utf8"], "PREVIEW_MISSING_FIXTURE_TASK")
    changed_request_pin = pin(changed_request.encode())
    raw = wire(dict(body, request_utf8=changed_request, request_sha256=changed_request_pin))
    tampered.write_bytes(raw)
    tampered_common = list(altered("--preview", tampered))
    tampered_common[tampered_common.index("--preview-sha256") + 1] = pin(raw)
    _, _, bad_apply, bad_test = approvals(project=project, source=source, sandbox=sandbox,
                                          manifest=manifest, request=changed_request_pin, preview=pin(raw))
    refuse("VALID_DIGEST_WRONG_REQUEST",
           (*tampered_common, "--approve-apply", bad_apply, "--approve-test", bad_test))
    tampered.unlink()
    need(snapshot(root) == untampered and snapshot(project) == source_before, "NEGATIVE_FLOW_WROTE_FILES")

    evidence["phase"] = "half-execute"
    row = report(run(launcher, root, "fixture-execute", *common, *approved),
                 "VERIFIED", "HALF_EXECUTE_FAILED")
    delivery = sandbox / ("tx-" + ID) / "work.py"
    need(row["transaction_id"] == ID and row["intent_sha256"] == intent and row["release"] is False
         and row["restored"] is False and row["reason"] == "FIXED_POLICY_PASS"
         and same_path(row["delivery"], delivery), "TERMINAL_SCOPE_OR_RELEASE")
    need(delivery.read_bytes() == CHANGED and (delivery.parent / "before.bin").read_bytes() == ORIGINAL
         and snapshot(project) == source_before, "FINAL_BYTES_OR_SOURCE_DRIFT")
    baseline = expect_verdict(row["baseline"], "FAIL", ORIGINAL, [(2, True), (2, False)], policy)
    result = expect_verdict(row["result"], "PASS", CHANGED, [(2, True), (3, True)], policy)
    journal_raw = (delivery.parent / "state.json").read_bytes()
    record, checksum = exact_json(journal_raw)
    expected_record = dict(intent=expected, baseline=row["baseline"], result=row["result"],
                           restored=False, reason="FIXED_POLICY_PASS", phase="VERIFIED")
    need(checksum == sha(record) and wire(record) == wire(expected_record),
         "INDEPENDENT_JOURNAL_CHECK_FAILED")

    evidence["phase"] = "half-status-process"
    terminal_state = snapshot(root)
    ref = ("--root", sandbox, "--transaction-id", ID, "--intent-sha256", intent)
    rerun = report(run(launcher, root, "fixture-status", *ref), "VERIFIED", "FRESH_STATUS_FAILED")
    need(wire(rerun) == wire(row) and snapshot(root) == terminal_state, "STATUS_NOT_READ_ONLY")
    recovered = report(run(launcher, root, "fixture-recover", *ref), "VERIFIED", "FRESH_RECOVER_FAILED")
    need(wire(recovered) == wire(row) and snapshot(root) == terminal_state, "RECOVER_NOT_READ_ONLY")
    # A separate execute replay must also return the existing state. This
    # checks observable bytes and write times; it is not process telemetry.
    rerun = report(run(launcher, root, "fixture-execute", *common, *approved),
                   "VERIFIED", "EXECUTE_REENTRY_FAILED")
    need(wire(rerun) == wire(row) and snapshot(root) == terminal_state, "REPLAY_CHANGED_STATE")
    evidence["phase"] = "half-verdict-consistency"
    evidence["decision"] = check_terminals(root, launcher, common, row, policy)
    evidence.update({
        "phase": "complete", "status": "NATIVE_WINDOWS_INSTALLED_FIXTURE_TRANSACTION_PASS",
        "fixture_sha256": fixture_sha, "proposal_sha256": expected["proposal_sha256"],
        "policy_sha256": policy, "candidate_sha256": pin(CHANGED), "intent_sha256": intent,
        "original_sha256_before": pin(ORIGINAL), "original_sha256_after": pin(source.read_bytes()),
        "manifest_sha256": manifest, "request_sha256": request_sha, "preview_sha256": preview_sha,
        "diff_sha256": pin(DIFF.encode()), "journal_sha256": pin(journal_raw),
        "approval_source": "external_ci_fixed_public_fixture_independent_digest_reconstruction",
        "baseline": baseline, "candidate": result, "fresh_status": "VERIFIED", "fresh_recover": "VERIFIED",
        "execute_reentry_same_terminal_receipt": True, "unchanged_status_journal_and_bytes": True,
        "process_telemetry": "not_measured", "release": False,
    })


def main(evidence, installed, scratch, commit, bundle_pin):
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
         "ISOLATED_INTERPRETER_REQUIRED")
    if os.name == "nt":
        need(not ctypes.windll.shell32.IsUserAnAdmin(), "WINDOWS_STANDARD_HARNESS_REQUIRED")
    else:
        need(sys.platform.startswith("linux") and os.geteuid() != 0, "LINUX_NONROOT_REQUIRED")
    need(re.fullmatch(r"[a-f0-9]{40}", commit) and re.fullmatch(r"[a-f0-9]{64}", bundle_pin),
         "INVALID_CI_PROVENANCE")
    installed = Path(installed).resolve(strict=True)
    scratch = Path(scratch).resolve(strict=True)
    receipt = exact_json((installed / "bundle-manifest.json").read_bytes())
    source_record = exact_json((installed / "SOURCE-PROVENANCE.json").read_bytes())
    need(receipt["sha256"] == bundle_pin and receipt["status"] == "FILES_INSTALLED_NOT_EXECUTED"
         and receipt["workspace_relative_path"] == installed.name
         and source_record["candidate_commit"] == commit, "MISMATCHED_INSTALL_PROVENANCE")
    evidence.update(candidate_commit=commit, bundle_sha256=bundle_pin)
    with TemporaryDirectory(prefix="half-", dir=scratch) as item:
        runtime = Path(item).resolve()
        need(not runtime.is_relative_to(installed) and not installed.is_relative_to(runtime),
             "INSTALL_AND_TEST_DIRECTORIES_OVERLAP")
        if os.name == "nt":
            exercise(runtime, installed / "preview" / "launch.py", evidence)
        else:
            portable(evidence, installed, runtime)


if __name__ == "__main__":
    evidence = {"phase": "start", "status": "HOLD", "fixture_kind": "public_synthetic_ci_only",
                "owner_machine_acceptance": "not_run", "formal_w07_acceptance": False}
    try:
        main(evidence, *sys.argv[1:])
    except (OSError, TypeError, ValueError, KeyError, RuntimeError, subprocess.TimeoutExpired) as exc:
        evidence["status"] = "HOLD"
        detail = str(exc)
        evidence["reason"] = detail if re.fullmatch(r"[A-Z_]{4,64}", detail) else type(exc).__name__
    print(json.dumps(evidence, sort_keys=True))
    expected = ("NATIVE_WINDOWS_INSTALLED_FIXTURE_TRANSACTION_PASS" if os.name == "nt"
                else "INSTALLED_PORTABLE_HALF_DECISION_PASS")
    raise SystemExit(0 if evidence["status"] == expected else 2)
