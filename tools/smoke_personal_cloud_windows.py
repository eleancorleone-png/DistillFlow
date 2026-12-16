"""Smoke-test offline preview against a verified, already-materialized Windows stage."""

import argparse
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


_RUNTIME_ENV = frozenset({
    "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA",
})


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--stage", required=True, type=Path,
                        help="absolute root of a verified, materialized bundle")
    args = parser.parse_args(argv)
    if os.name != "nt":
        parser.error("requires native Windows")
    if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
        parser.error("start this smoke with Python -I -B -S")
    if not args.stage.is_absolute():
        parser.error("--stage must be absolute")
    stage = args.stage.resolve(strict=True)
    checkout = Path(__file__).resolve().parents[1]
    _need(stage != checkout, "stage must not be the source checkout")
    launcher = stage / "preview" / "launch.py"
    package = stage / "distillflow"
    _need(launcher.is_file() and (package / "__init__.py").is_file(),
          "stage lacks preview launcher or package")

    sys.path.insert(0, str(stage))
    import distillflow
    from distillflow import FilePersonal, LocalEntry, LocalVersion, manifest_sha256
    from distillflow._ollama import wire

    _need(Path(distillflow.__file__).resolve() == package / "__init__.py",
          "fixture must use the staged package")
    with TemporaryDirectory(prefix="distillflow-cloud-smoke-") as temp:
        root = Path(temp).resolve()
        _need(not root.is_relative_to(stage) and not root.is_relative_to(checkout),
              "preview must start outside the stage and checkout")
        help_run = _invoke(launcher, root, "--help")
        _need(help_run.returncode == 0 and b"preview" in help_run.stdout,
              "packaged launcher --help failed")
        _need(_invoke(launcher, root, "send").returncode == 2,
              "preview launcher accepted another subcommand")

        # Real native FILE; synthetic public source, no provider, mocks, or ledger.
        raw = b"def bump(i):\n    return i - 1\n"
        source = root / "drop.txt"
        source.write_bytes(raw)
        database = root / "local.p30db"
        files = FilePersonal.initialize(database, principal_id="operator", project_id="demo")
        approval = files.approve_new(source, sha256=_digest(raw), length=len(raw))
        delivery = files.deliver(approval)
        entry = LocalEntry("app.py", LocalVersion.from_delivery(delivery))
        pin = manifest_sha256(files.installation, (entry,))
        spec = root / "edit.json"
        spec.write_bytes(wire(dict(
            installation=asdict(files.installation), files={"app.py": delivery},
            task="Increment instead of decrement.", target="app.py", symbol="bump", required=[],
        )))
        fixture = {path: path.read_bytes() for path in (source, database, spec)}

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
        _need(artifact["manifest_sha256"] == pin and artifact["source_sha256"] == _digest(raw),
              "preview scope does not match the approved fixture")

        wrong_pin = ("0" if pin[0] != "0" else "1") + pin[1:]
        refused_out = root / "must-not-exist.json"
        refused = _invoke(launcher, root, *common, wrong_pin, "--out", str(refused_out))
        _need(refused.returncode == 2 and not refused.stdout
              and json.loads(refused.stderr)["status"] == "HOLD", "wrong pin did not HOLD")
        _need(not refused_out.exists(), "wrong pin created an output")
        _need(all(path.read_bytes() == before for path, before in fixture.items()),
              "preview modified source, specification, or native FILE database")
        print(json.dumps({
            "status": "NATIVE_WINDOWS_STAGED_PREVIEW_PASS",
            "preview_status": reply["status"],
            "manifest_sha256": pin,
            "artifact_sha256": reply["artifact_sha256"],
            "request_sha256": request,
            "wrong_pin": "HOLD_NO_OUTPUT",
            "fixture_unchanged": True,
            "workspace_installer_exercised": False,
        }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
