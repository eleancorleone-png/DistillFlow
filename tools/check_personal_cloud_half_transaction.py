"""Independent installed Windows test of the fixed public half transaction.

Call only after the current ordinary-user harness validates the token and
verifies the installed bytes against the input archive. No product imports.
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
    need(type(data) is dict and data.get("status") == status
         and data.get("policy_sha256") == policy and data.get("source_sha256") == pin(source)
         and type(data.get("case_count")) is int and data["case_count"] == 2
         and type(data.get("passed")) is int and type(data.get("failed")) is int
         and data.get("results") == [{"observed": v, "passed": ok} for v, ok in expected]
         and data.get("passed") == sum(ok for _, ok in expected)
         and data.get("failed") == 2 - sum(ok for _, ok in expected), "VERDICT_SCOPE_OR_RESULTS")
    need(all(type(row["observed"]) is int and type(row["passed"]) is bool
             for row in data["results"]), "VERDICT_TYPES")
    return {k: data[k] for k in ("status", "source_sha256", "case_count", "passed", "failed", "results")}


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
    need(checksum == sha(record) and wire(record["intent"]) == wire(expected)
         and record["phase"] == "VERIFIED" and record["baseline"] == row["baseline"]
         and record["result"] == row["result"], "INDEPENDENT_JOURNAL_CHECK_FAILED")

    evidence["phase"] = "half-status-process"
    terminal_state = snapshot(root)
    ref = ("--root", sandbox, "--transaction-id", ID, "--intent-sha256", intent)
    rerun = report(run(launcher, root, "fixture-status", *ref), "VERIFIED", "FRESH_STATUS_FAILED")
    need(wire(rerun) == wire(row) and snapshot(root) == terminal_state, "STATUS_NOT_READ_ONLY")
    # A separate execute replay must also return the existing state. This
    # checks observable bytes and write times; it is not process telemetry.
    rerun = report(run(launcher, root, "fixture-execute", *common, *approved),
                   "VERIFIED", "EXECUTE_REENTRY_FAILED")
    need(wire(rerun) == wire(row) and snapshot(root) == terminal_state, "REPLAY_CHANGED_STATE")
    evidence.update({
        "phase": "complete", "status": "NATIVE_WINDOWS_INSTALLED_FIXTURE_TRANSACTION_PASS",
        "fixture_sha256": fixture_sha, "proposal_sha256": expected["proposal_sha256"],
        "policy_sha256": policy, "candidate_sha256": pin(CHANGED), "intent_sha256": intent,
        "original_sha256_before": pin(ORIGINAL), "original_sha256_after": pin(source.read_bytes()),
        "manifest_sha256": manifest, "request_sha256": request_sha, "preview_sha256": preview_sha,
        "diff_sha256": pin(DIFF.encode()), "journal_sha256": pin(journal_raw),
        "approval_source": "external_ci_fixed_public_fixture_independent_digest_reconstruction",
        "baseline": baseline, "candidate": result, "fresh_status": "VERIFIED",
        "execute_reentry_same_terminal_receipt": True, "unchanged_status_journal_and_bytes": True,
        "process_telemetry": "not_measured", "release": False,
    })


def main(evidence, installed, scratch, commit, bundle_pin):
    need(os.name == "nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
         and not ctypes.windll.shell32.IsUserAnAdmin(), "WINDOWS_STANDARD_HARNESS_REQUIRED")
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
        exercise(runtime, installed / "preview" / "launch.py", evidence)


if __name__ == "__main__":
    evidence = {"phase": "start", "status": "HOLD", "fixture_kind": "public_synthetic_ci_only",
                "owner_machine_acceptance": "not_run", "formal_w07_acceptance": False}
    try:
        main(evidence, *sys.argv[1:])
    except (OSError, TypeError, ValueError, KeyError, RuntimeError, subprocess.TimeoutExpired) as exc:
        detail = str(exc)
        evidence["reason"] = detail if re.fullmatch(r"[A-Z_]{4,64}", detail) else type(exc).__name__
    print(json.dumps(evidence, sort_keys=True))
    raise SystemExit(0 if evidence["status"] == "NATIVE_WINDOWS_INSTALLED_FIXTURE_TRANSACTION_PASS" else 2)
