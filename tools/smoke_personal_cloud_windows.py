"""Exercise the shipped Windows bundle through prepare and offline preview."""

import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory


_RUNTIME_ENV = frozenset({
    "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA",
})


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _wrong_digest(value):
    return ("0" if value[0] != "0" else "1") + value[1:]


def _need(condition, message):
    if not condition:
        raise RuntimeError(message)


def _invoke(launcher, cwd, *args):
    return subprocess.run(
        [sys.executable, "-I", "-B", "-S", str(launcher), *args],
        cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=45,
        env={key: value for key, value in os.environ.items() if key.upper() in _RUNTIME_ENV},
        check=False,
    )


def _snapshot(root):
    return {p.relative_to(root): (p.read_bytes() if p.is_file() else None)
            for p in root.rglob("*")}


def _check_installed(stage, receipt_path):
    # The CI harness independently verifies installer receipt, account and token.
    # Do not relabel an elevated staged smoke as an installed-user run.
    _need(receipt_path is not None and receipt_path.is_absolute(),
          "--installed requires an absolute --install-receipt")
    _need(not ctypes.windll.shell32.IsUserAnAdmin(),
          "installed smoke must run under the standard-user harness")
    receipt = json.loads(receipt_path.read_bytes())
    _need(receipt.get("status") == "FILES_INSTALLED_NOT_EXECUTED",
          "installer did not report installed files")
    relative = receipt.get("workspace_relative_path")
    _need(isinstance(relative, str) and relative == stage.name
          and relative.startswith("distillflow-personal-cloud@"),
          "installer receipt does not match the installed bundle")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--stage", required=True, type=Path,
                        help="absolute root of a verified, materialized bundle")
    parser.add_argument("--installed", action="store_true",
                        help="label an installed run from the standard-user CI harness")
    parser.add_argument("--install-receipt", type=Path,
                        help="absolute path to the workspace installer receipt")
    args = parser.parse_args(argv)
    if os.name != "nt":
        parser.error("requires native Windows")
    if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
        parser.error("start this smoke with Python -I -B -S")
    if not args.stage.is_absolute():
        parser.error("--stage must be absolute")
    if args.installed != (args.install_receipt is not None):
        parser.error("--installed and --install-receipt must be used together")
    stage = args.stage.resolve(strict=True)
    checkout = Path(__file__).resolve().parents[1]
    _need(stage != checkout, "stage must not be the source checkout")
    launcher = stage / "preview" / "launch.py"
    _need(launcher.is_file() and (stage / "distillflow" / "__init__.py").is_file(),
          "stage lacks preview launcher or package")
    if args.installed:
        _check_installed(stage, args.install_receipt)

    with TemporaryDirectory(prefix="distillflow-cloud-smoke-") as temp:
        root = Path(temp).resolve()
        _need(not root.is_relative_to(stage) and not root.is_relative_to(checkout),
              "launcher must start outside the stage and checkout")
        help_run = _invoke(launcher, root, "--help")
        _need(help_run.returncode == 0 and b"preview" in help_run.stdout
              and b"prepare" in help_run.stdout, "packaged launcher --help failed")
        _need(_invoke(launcher, root, "send").returncode == 2,
              "launcher accepted another subcommand")

        # The fixture operator knows the source and establishes its own digest and length.
        raw = b"def bump(i):\n    return i - 1\n"
        source_sha = _digest(raw)
        source = root / "app.py"
        source.write_bytes(raw)

        def prepare(work, *, digest=source_sha, length=len(raw), approved=True):
            return _invoke(
                launcher, root, "prepare",
                "--source", str(source),
                "--sha256", digest, "--length", str(length),
                "--project", "demo", "--symbol", "bump",
                "--task", "Increment instead of decrement.",
                "--work", str(work),
                *(("--approve-local-snapshot",) if approved else ()),
            )

        for label, inputs in (
            ("wrong-digest", {"digest": _wrong_digest(source_sha)}),
            ("missing-approval", {"approved": False}),
            ("wrong-length", {"length": len(raw) + 1}),
        ):
            denied_work = root / label
            denied = prepare(denied_work, **inputs)
            _need(denied.returncode != 0, f"{label}: prepare unexpectedly succeeded")
            _need(b'"PREPARED"' not in denied.stdout and not (denied_work / "edit-spec.json").exists(),
                  f"{label}: prepare exposed a specification on refusal")
            _need(source.read_bytes() == raw, f"{label}: prepare modified original source")

        work = root / "workspace"
        prepared = prepare(work)
        _need(prepared.returncode == 0, f"prepare failed: {prepared.stderr!r}")
        prepared_reply = json.loads(prepared.stdout)
        pin = prepared_reply["manifest_sha256"]
        spec = Path(prepared_reply["spec"])
        _need(prepared_reply["status"] == "PREPARED" and re.fullmatch(r"[0-9a-f]{64}", pin),
              "prepare did not return PREPARED and a manifest digest")
        _need(spec.is_absolute() and spec.resolve(strict=True) == work / "edit-spec.json",
              "prepare did not return its fresh work specification")
        fixture = _snapshot(work)
        _need(fixture and source.read_bytes() == raw, "prepare changed the source or made no workspace")
        _need(prepare(work).returncode != 0 and _snapshot(work) == fixture,
              "prepare overwrote a used workspace")

        common = ("preview", "--spec", str(spec), "--manifest-sha256")
        out = root / "preview.json"
        good = _invoke(launcher, root, *common, pin, "--out", str(out))
        _need(good.returncode == 0, f"preview failed: {good.stderr!r}")
        reply = json.loads(good.stdout)
        body = out.read_bytes()
        artifact = json.loads(body)
        request = _digest(artifact["request_utf8"].encode("utf-8"))
        _need(reply["status"] == artifact["status"] == "PREVIEW", "no PREVIEW status")
        _need(reply["artifact_sha256"] == _digest(body), "wrong artifact SHA-256")
        _need(reply["request_sha256"] == artifact["request_sha256"] == request,
              "wrong request SHA-256")
        _need(artifact["manifest_sha256"] == pin and artifact["source_sha256"] == source_sha,
              "preview scope does not match the approved fixture")

        wrong_pin = _wrong_digest(pin)
        refused_out = root / "must-not-exist.json"
        refused = _invoke(launcher, root, *common, wrong_pin, "--out", str(refused_out))
        _need(refused.returncode == 2 and not refused.stdout
              and json.loads(refused.stderr)["status"] == "HOLD", "wrong pin did not HOLD")
        _need(not refused_out.exists(), "wrong pin created an output")
        refused_overwrite = _invoke(launcher, root, *common, wrong_pin, "--out", str(out))
        _need(refused_overwrite.returncode == 2 and not refused_overwrite.stdout
              and json.loads(refused_overwrite.stderr)["status"] == "HOLD"
              and out.read_bytes() == body, "wrong pin overwrote a previous output")
        _need(source.read_bytes() == raw and _snapshot(work) == fixture,
              "launcher modified original source or prepared workspace")
        print(json.dumps({
            "status": ("NATIVE_WINDOWS_INSTALLED_FLOW_PASS" if args.installed
                       else "NATIVE_WINDOWS_STAGED_PREVIEW_PASS"),
            "prepare_status": prepared_reply["status"],
            "preview_status": reply["status"],
            "manifest_sha256": pin,
            "artifact_sha256": reply["artifact_sha256"],
            "request_sha256": request,
            "prepare_refusals": ["wrong_digest", "missing_approval", "wrong_length", "used_workspace"],
            "wrong_pin": "HOLD_NO_OUTPUT_OR_OVERWRITE",
            "fixture_unchanged": True,
            "workspace_installer_exercised": args.installed,
        }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
