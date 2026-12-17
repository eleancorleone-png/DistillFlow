"""035 CI only. A fixed public allowlist never supplies the reader's input."""
from base64 import b64decode, b64encode
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve(strict=True).parent))
import check_personal_cloud_half_transaction as oracle


def allowed():
    # Independent 027 truth. No product imports, live identifiers or paths.
    _, proposal, policy = oracle.fixture_pins()
    plan = dict(target=oracle.TARGET, symbol=oracle.SYMBOL, diff=oracle.DIFF,
                source_sha256=oracle.pin(oracle.ORIGINAL), candidate_sha256=oracle.pin(oracle.CHANGED),
                proposal_sha256=proposal, policy_sha256=policy, case_count=2)

    def arm(old):
        return dict(status="FAIL" if old else "PASS", policy_sha256=policy,
                    source_sha256=plan["source_sha256" if old else "candidate_sha256"],
                    case_count=2, passed=1 if old else 2, failed=1 if old else 0,
                    results=[dict(observed=2, passed=True),
                             dict(observed=2 if old else 3, passed=not old)])

    return oracle.wire(dict(
        schema="DF.PUBLIC.HALF.RESULT/1", status="ISOLATED_VERIFIED",
        task_utf8=oracle.TASK, task_sha256=oracle.pin(oracle.TASK.encode()),
        plan=plan, plan_sha256=oracle.sha(plan), policy=oracle.POLICY,
        baseline=arm(True), candidate=arm(False),
        synthetic_only=True, release=False, authorized_dispatch=False,
        restore_authority=False, formal_acceptance=False,
        limits=["ISOLATED_COPY_ONLY", "TWO_ORDERED_CASES_ONLY", "ORIGINAL_NOT_REPLACED"],
        pending=["OUTSIDE_FIXTURE_NOT_VERIFIED", "PRODUCER_NOT_AUTHENTICATED"],
        next_action="REVIEW_ONLY_NO_REPLAY"))


def review(launcher, cwd, raw, pin):
    oracle.need(0 < len(raw) <= 8192 and raw == allowed() and oracle.pin(raw) == pin, "PUBLIC_GATE")
    cwd.mkdir(mode=0o700)
    path = cwd / "task-result.json"
    with path.open("xb") as stream:
        stream.write(raw)
    original = oracle.snapshot(cwd)
    for args in (("--sha256", pin), ()):
        proc = oracle.run(launcher, cwd, "task-result-review", "--file", path, *args)
        out = oracle.report(proc, "TASK_RESULT_REVIEW", "INSTALLED_READER")
        expected = dict(status="TASK_RESULT_REVIEW", sha256=pin,
                        pin="MATCH" if args else "NOT_PROVIDED", origin="UNVERIFIED",
                        authorized_dispatch=False, release=False, result=oracle.exact_json(raw))
        oracle.need(not proc.stderr and oracle.wire(out) == oracle.wire(expected)
                    and oracle.snapshot(cwd) == original, "READ_ONLY_RESULT")

    def denied(file, *args):
        proc = oracle.run(launcher, cwd, "task-result-review", "--file", file, *args)
        oracle.need(proc.returncode == 2 and not proc.stdout and oracle.exact_json(proc.stderr) ==
                    dict(status="HOLD", authorized_dispatch=False, release=False), "READER_REFUSAL")

    denied(path, "--sha256", oracle.wrong(pin))
    denied(path, "--sha256", pin, "--sha256", pin)
    bad = cwd / "bad.json"
    for data in (raw.replace(b'"observed":3', b'"observed":2'), b'{"release":false,' + raw[1:],
                 raw[:-1] + b',"extra":0}', raw.replace(b"RESULT/1", b"RESULT/2"), b" " * 8193):
        oracle.need(data != raw, "INVALID_MUTATION")
        bad.write_bytes(data)
        denied(bad)
        bad.unlink()
    oracle.need(oracle.snapshot(cwd) == original, "READER_DRIFT")


def _relay():
    oracle.need(sys.platform == "linux" and os.geteuid() != 0, "NOT_LINUX_NONROOT")
    relay = os.environ.pop("DF_RESULT_B64", "")
    pin = os.environ.pop("DF_RESULT_SHA", "")
    oracle.need(0 < len(relay) <= 10924 and re.fullmatch("[a-f0-9]{64}", pin), "MISSING_RELAY")
    raw = b64decode(relay, validate=True)
    oracle.need(raw == allowed() and oracle.pin(raw) == pin
                and b64encode(raw).decode("ascii") == relay, "UNEXPECTED_RELAY")
    return raw, pin


def linux_installed(launcher, recipient, bundle):
    """036: review only against the just-verified offline-kit installation."""
    raw, pin = _relay()
    oracle.need(re.fullmatch("[a-f0-9]{64}", bundle), "PACKAGE_DIGEST")
    launch, cwd = Path(launcher), Path(recipient)
    oracle.need(launch.is_absolute() and cwd.is_absolute() and
                launch.name == "launch.py" and launch.parent.name == "preview" and
                launch.resolve(strict=True) == launch and
                cwd.parent.resolve(strict=True) == cwd.parent and not cwd.exists() and
                not cwd.is_symlink() and not cwd.is_relative_to(launch.parents[1]) and
                not launch.is_relative_to(cwd),
                "BOUND_INSTALLED_REVIEW")
    review(launch, cwd, raw, pin)
    print(oracle.wire(dict(status="INSTALLED_LINUX_036_RESULT_READ_PASS", nonroot=True,
                           bundle_sha256=bundle, result_sha256=pin, bytes_received=len(raw),
                           same_run_windows_relay=True, pin="MATCH", origin="UNVERIFIED",
                           wrong_pin_rejected=True, modified_input_rejected=True,
                           reader_uses_existing_offline_kit_install=True,
                           linux_ui=False, release=False, formal_acceptance=False)).decode())


def linux():
    raw, pin = _relay()
    bundle = os.environ.pop("DF_SAME_BUNDLE", "")
    oracle.need(re.fullmatch("[a-f0-9]{64}", bundle), "PACKAGE_DIGEST")
    # Import only after removing the relay from the build's inherited env.
    import check_personal_cloud_bundle_ci as ci
    with TemporaryDirectory() as directory:
        root = Path(directory).resolve(strict=True)
        archive = ci.build(root / "clean" / "preview.zip")
        oracle.need(oracle.pin(archive) == bundle, "PACKAGE_DIGEST")
        ci.checked_bodies(archive, bundle)
        workspace = root / "private"
        workspace.mkdir(mode=0o700)
        ci.installer.consent_workspace(workspace, initialize=True)
        receipt = ci.installer.install(workspace, archive, bundle)
        oracle.need(receipt["status"] == "FILES_INSTALLED_NOT_EXECUTED"
                    and receipt["workspace_relative_path"] == ci.LABEL
                    and receipt["sha256"] == bundle, "PACKAGE_INSTALL")
        review(workspace / ci.LABEL / "preview/launch.py", root / "recipient", raw, pin)
    oracle.need(not root.exists(), "TEMP_CLEANUP")
    print(oracle.wire(dict(status="INSTALLED_LINUX_RESULT_READ_PASS", nonroot=True,
                           bundle_sha256=bundle, result_sha256=pin, bytes_received=len(raw),
                           same_run_windows_relay=True, pin="MATCH", origin="UNVERIFIED",
                           wrong_pin_rejected=True, modified_input_rejected=True,
                           linux_ui=False, release=False, formal_acceptance=False)).decode())


if __name__ == "__main__":
    if sys.argv[1:] == ["linux"]:
        linux()
    elif len(sys.argv) == 5 and sys.argv[1] == "linux-installed":
        linux_installed(*sys.argv[2:])
    elif sys.argv[1:] == ["expected-sha"]:
        print(oracle.pin(allowed()))
    elif sys.argv[1:] == ["mask"] and os.environ.get("GITHUB_ACTIONS") == "true":
        # Runner command before any step with relay environment; not the input.
        print("::add-mask::" + b64encode(allowed()).decode("ascii"))
    else:
        raise SystemExit(2)
