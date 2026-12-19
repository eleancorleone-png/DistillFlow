"""Windows CI 089 only: ordinary staging and protected byte-for-byte sealing."""
import contextlib
from io import StringIO
import json
import os
from pathlib import Path
import runpy
import sys


LABEL = "distillflow-windows-ci-preflight-089@0.76.0"


def run(mode, installer_path, archive, pin, workspace, *rest):
    installer = runpy.run_path(installer_path)
    need = installer["need"]
    workspace = Path(workspace)
    if mode == "stage":
        need(not rest, "unexpected stage argument")
        installer["require_standard_user"]()
        installer["plain_path"](workspace.parent, directory=True)
        workspace.mkdir()
        with contextlib.redirect_stdout(StringIO()):
            status = installer["main"](["init-workspace", str(workspace)])
        need(status == 0, "ordinary workspace initialization failed")
        return installer["main"](["install", archive, "--sha256", pin,
                                  "--workspace", str(workspace)])

    need(mode == "seal" and len(rest) == 1, "unexpected seal arguments")
    protected = Path(rest[0])
    raw = installer["small_file"](archive, installer["MAX_ARCHIVE"])
    package, bodies = installer["verify"](raw, pin)
    need(package["id"] + "@" + package["version"] == LABEL, "wrong pilot label")
    receipt = {"status": "FILES_INSTALLED_NOT_EXECUTED", "sha256": pin,
               "package": package, "workspace_relative_path": LABEL}
    manifest = installer["MANIFEST"]
    bodies[manifest] = json.dumps(receipt, sort_keys=True).encode("ascii")
    wanted_dirs = {str(parent).replace("\\", "/") for name in bodies
                   for parent in Path(name).parents if parent != Path(".")}

    source = installer["plain_path"](workspace / LABEL, directory=True)
    observed = {}
    observed_dirs = set()

    def inspect(folder):
        with os.scandir(folder) as children:
            for node in children:
                leaf = Path(node.path)
                key = leaf.relative_to(source).as_posix()
                if key in wanted_dirs:
                    installer["plain_path"](leaf, directory=True)
                    observed_dirs.add(key)
                    inspect(leaf)
                else:
                    need(key in bodies, "unexpected staged entry")
                    body = installer["small_file"](leaf, len(bodies[key]))
                    need(body == bodies[key], "staged member or receipt differs from pinned archive")
                    observed[key] = body

    inspect(source)
    need(observed.keys() == bodies.keys() and observed_dirs == wanted_dirs,
         "staged inventory does not match pinned archive")
    # No privileged recursive copy or rename of an ordinary-owned tree:
    # materialize only the checked in-memory bytes, with destination ACL inheritance.
    installer["plain_path"](protected.parent, directory=True)
    protected.mkdir()
    destination = protected / LABEL
    destination.mkdir()
    for name, body in sorted(observed.items()):
        leaf = destination.joinpath(*name.split("/"))
        leaf.parent.mkdir(parents=True, exist_ok=True)
        with leaf.open("xb") as out:
            out.write(body)
        need(installer["small_file"](leaf, len(body)) == body, "sealed bytes differ")
    print(json.dumps(receipt, sort_keys=True))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(run(*sys.argv[1:]))
    except (ValueError, OSError, RuntimeError) as exc:
        print(f"HOLD: {exc}", file=sys.stderr)
        sys.exit(2)
