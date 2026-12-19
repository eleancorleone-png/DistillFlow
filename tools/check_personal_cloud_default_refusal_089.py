"""089's Linux control: actual non-root default install and unchanged 081 refusal."""
import hashlib
import json
import os
import runpy
from pathlib import Path
import subprocess
import sys
import tempfile

import build_personal_cloud_bundle as builder
import bundle_installer as installer


def main():
    if sys.platform != "linux" or os.geteuid() == 0:
        raise RuntimeError("089 Linux control requires a non-root Linux process")
    repo = Path(__file__).resolve().parents[1]
    candidate = os.environ["GITHUB_SHA"]
    with tempfile.TemporaryDirectory(prefix="df-linux-089-") as tmp:
        root = Path(tmp)
        paths = [root / "normal.zip", root / "normal-repeat.zip"]
        results = [builder.build(repo, path, candidate) for path in paths]
        raw = paths[0].read_bytes()
        installer.need(raw == paths[1].read_bytes() and results[0] == results[1],
                       "ordinary package build was not reproducible")
        try:
            builder.build(repo, root / "pilot.zip", candidate, windows_ci_089_pilot=True)
        except installer.Held as exc:
            installer.need(str(exc) == "Windows CI 089 pilot requires its committed origin module"
                           and not (root / "pilot.zip").exists(),
                           "Linux pilot package refused for unexpected reason or archive appeared")
        else:
            raise RuntimeError("pilot unexpectedly packaged on Linux")
        pin = hashlib.sha256(raw).hexdigest()
        _, members = installer.verify(raw, pin)
        provenance = json.loads(members[builder.PROVENANCE])
        installer.need(provenance["candidate_commit"] == candidate
                       and builder.WINDOWS_CI_089_ORIGIN not in members
                       and builder.WINDOWS_CI_089_ORIGIN not in provenance["blobs"]
                       and not any(builder.WINDOWS_CI_090_KEEP_IO in collection for collection in (members, provenance["blobs"])),
                       "default archive contains pilot authority or wrong provenance")
        workspace = root / "install"
        workspace.mkdir(mode=0o700)
        installer.consent_workspace(workspace, initialize=True)
        receipt = installer.install(workspace, raw, pin)
        installed = workspace / receipt["workspace_relative_path"]
        installer.need(receipt["status"] == "FILES_INSTALLED_NOT_EXECUTED"
                       and not (installed / builder.WINDOWS_CI_089_ORIGIN).exists()
                       and not (installed / builder.WINDOWS_CI_090_KEEP_IO).exists(),
                       "unexpected ordinary installation or pilot module")
        witness = subprocess.run(
            [sys.executable, "-I", "-B", "-S",
             str(repo / "tools/check_personal_cloud_task_bound_integer_view_081.py"),
             "--linux", str(installed), str(root)],
            check=True, cwd=root, capture_output=True, text=True, timeout=120,
        )
        result = json.loads(witness.stdout)
        installer.need(not witness.stderr and result["status"] == "INSTALLED_TASK_BOUND_INTEGER_VIEW_PASS_081"
                       and result["platform"] == "linux" and result["new_mode_no_bind"] is True
                       and result["old_078_projection_preserved"] is True
                       and result["formal_acceptance"] is False,
                       "installed 081 refusal or 078 regression missing")
        # Exercise the actual 089 spelling as well as the unchanged 081 control.
        # Reuse 081's independently authored synthetic task/binding machinery.
        old081 = runpy.run_path(str(repo / "tools/check_personal_cloud_task_bound_integer_view_081.py"))
        invoke_root = root / "direct-089"
        invoke_root.mkdir(mode=0o700)
        caller = invoke_root / "caller"
        caller.mkdir(mode=0o700)
        task = invoke_root / "task.txt"
        task.write_bytes(b"Goal: Compare SyntheticMarker089 arithmetic.\n")
        fixture = old081["OLD"]["fixture"](invoke_root / "match", "match")
        launch = installed / "preview" / "launch.py"
        args, _verdict = old081["prepared"](launch, caller, task, fixture, "match")
        preliminary = {p: p.read_bytes() for p in invoke_root.rglob("*") if p.is_file()}
        direct_089_refusal_processes = old081["denied_launch"](
            launch, caller, [*args, "--ci089-admission"], fixture[0])
        direct_090_refusal_processes = None
        if os.environ.get("GITHUB_REF") in ("refs/heads/work/w12-ci090-process-bound-explicit-result-keep",
                                             "refs/heads/work/w12-ci090-synthetic-result-keep-b"):
            direct_090_refusal_processes = old081["denied_launch"](
                launch, caller, [*args, "--ci090-admission"], fixture[0])
        direct_090_result_keep_refusal_processes = None
        if os.environ.get("GITHUB_REF") == "refs/heads/work/w12-ci090-synthetic-result-keep-b":
            direct_090_result_keep_refusal_processes = old081["denied_launch"](
                launch, caller, [*args, "--ci090-result-keep"], fixture[0])
        installer.need(preliminary == {p: p.read_bytes() for p in invoke_root.rglob("*") if p.is_file()},
                       "direct Linux pilot refusal changed synthetic fixture files")
        print(json.dumps({"status": "INSTALLED_LINUX_DEFAULT_REFUSED_089",
                          "candidate_commit": candidate, "default_bundle_sha256": pin,
                          "pilot_origin_absent": True, "pilot_writer_absent": True, "nonroot": True,
                          "direct_089_refusal_processes": direct_089_refusal_processes,
                          "direct_090_refusal_processes": direct_090_refusal_processes,
                          "direct_090_result_keep_refusal_processes": direct_090_result_keep_refusal_processes,
                          "legacy_081": result, "formal_acceptance": False}, sort_keys=True))


if __name__ == "__main__":
    main()
