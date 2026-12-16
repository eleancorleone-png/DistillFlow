"""DistillFlow's offline, preview-only entry for a verified workspace bundle."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys


# Do not inherit interpreter search settings, provider keys, or other credentials.
_RUNTIME_ENV = frozenset({
    "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA",
})
_BOOTSTRAP = """
from pathlib import Path
import sys

root = Path(sys.argv[1])
sys.path.insert(0, str(root))
from distillflow import edit_cli

if Path(edit_cli.__file__).resolve() != root / "distillflow" / "edit_cli.py":
    raise SystemExit("Packaged preview module is unavailable")
raise SystemExit(edit_cli.main(["preview", *sys.argv[2:]]))
"""


def _json_path(value):
    path = Path(value)
    if not path.is_absolute() or path.suffix != ".json" or ".." in path.parts:
        raise argparse.ArgumentTypeError("expected an absolute .json path without '..'")
    # Preserve the original spelling for the existing FILE path checks.
    return value


def _pin(value):
    if re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise argparse.ArgumentTypeError("expected 64 lowercase SHA-256 hex digits")
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    verbs = parser.add_subparsers(dest="action", required=True)
    preview = verbs.add_parser("preview", allow_abbrev=False)
    preview.add_argument("--spec", required=True, type=_json_path)
    preview.add_argument("--manifest-sha256", required=True, type=_pin)
    preview.add_argument("--out", required=True, type=_json_path)
    args = parser.parse_args(argv)
    if os.name != "nt" or sys.version_info < (3, 11):
        parser.error("offline FILE preview requires Windows with Python 3.11 or newer")
    if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
        parser.error("start this launcher with Python -I -B -S")

    root = Path(__file__).resolve().parent.parent
    module = root / "distillflow" / "edit_cli.py"
    if not module.is_file():
        print(json.dumps({"status": "HOLD", "error": "MISSING_PACKAGED_MODULE"}), file=sys.stderr)
        return 2
    try:
        return subprocess.run(
            [sys.executable, "-I", "-B", "-S", "-c", _BOOTSTRAP, str(root),
             "--spec", args.spec, "--manifest-sha256", args.manifest_sha256, "--out", args.out],
            cwd=root, stdin=subprocess.DEVNULL,
            env={key: value for key, value in os.environ.items() if key.upper() in _RUNTIME_ENV},
            check=False,
        ).returncode
    except OSError:
        print(json.dumps({"status": "HOLD", "error": "PREVIEW_START_FAILED"}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
