"""Hosted ordinary Windows redaction and cleanup for the independent 0.91 helper."""
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys

OUTER = "9ff31dee7aebfc323ec675e5ac62184e49f168d2896b6da0f35417333449864e"
REF = "refs/heads/work/w14-real-first-check-witness-127"
LEAF = re.compile(r"DistillFlow-0\.91\.0-rehearsal-[0-9a-f]{32}")
REPARSE = 0x400


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def main():
    require(os.name == "nt" and len(sys.argv) == 3 and os.environ.get("GITHUB_ACTIONS") == "true"
            and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
            and os.environ.get("GITHUB_EVENT_NAME") == "push"
            and os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow"
            and os.environ.get("GITHUB_REF") == REF and sys.flags.isolated and sys.flags.no_site
            and sys.dont_write_bytecode, "HOST")
    kit, checkout_probe = (Path(arg) for arg in sys.argv[1:])
    require(kit.is_absolute() and checkout_probe.is_absolute(), "INPUT")
    try:
        with checkout_probe.open("rb"):
            pass
    except PermissionError:
        checkout_blocked = True
    else:
        checkout_blocked = False
    require(checkout_blocked, "CHECKOUT_ACCESSIBLE")
    local = Path(os.environ["LOCALAPPDATA"])
    require(local.is_absolute() and not list(local.iterdir()), "EMPTY_PROFILE_LOCAL_DIR")
    helper = Path(__file__).resolve().with_name("df091_first_check.py")
    require(helper.is_file() and helper.parent == kit.parent, "HELPER_LOCATION")
    r = subprocess.run([sys.executable, "-I", "-B", "-S", str(helper), str(kit)],
                       cwd=Path.cwd(), stdin=subprocess.DEVNULL, shell=False,
                       capture_output=True, timeout=120)
    try:
        row = json.loads(r.stdout) if 0 < len(r.stdout) <= 4096 else {}
    except ValueError:
        row = {}
    created = list(local.iterdir())
    if r.returncode != 0:
        reason = row.get("reason") if isinstance(row, dict) else None
        require(False, reason if type(reason) is str and re.fullmatch("[A-Z0-9_]{1,60}", reason)
                else "FIRST_CHECK_NONZERO")
    require(not r.stderr and type(row) is dict and row.keys() == {
            "status", "outer_sha256", "next", "local_only_install_dir"}
            and row["status"] == "OFFLINE_INSTALL_AND_DIAGNOSTIC_PASS" and row["outer_sha256"] == OUTER
            and row["next"] == "NOT_RUN_SYNTHETIC_PROJECT_LIFECYCLE", "RECEIPT")
    root = Path(row["local_only_install_dir"])
    require(root.parent == local and LEAF.fullmatch(root.name) and created == [root], "PRIVATE_ROOT_SCOPE")
    info = root.lstat()
    require(stat.S_ISDIR(info.st_mode) and not getattr(info, "st_file_attributes", 0) & REPARSE, "ROOT_TYPE")
    require({p.name for p in root.iterdir()} == {"installed","inputs"}, "EXPECTED_STAGE_ONE_ONLY")
    board = root / "installed" / "distillflow-personal-cloud@0.91.0" / "preview" / "launch.py"
    require(board.is_file(), "STAGE_ONE_LAUNCHER_ABSENT")
    shutil.rmtree(root)
    require(not list(local.iterdir()), "OWN_EXACT_CLEANUP")
    print(json.dumps({"status": "DF127_FIRST_CHECK_PASS", "outer_sha256": OUTER, "redacted": True,
                      "checkout_inaccessible": True, "exact_new_fixture_removed": True},
                     sort_keys=True,separators=(",",":")))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as ex:
        masked = str(ex)
        if not re.fullmatch("[A-Z0-9_]{1,60}", masked):
            masked = "HOSTED_WITNESS_FAILED"
        print("DF120_HOLD:FIRST_CHECK:"+masked+":NONE:0", file=sys.stderr)
        raise SystemExit(2)
