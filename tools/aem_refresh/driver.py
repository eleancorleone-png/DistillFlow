"""Read-only adapter to locate exact public off-branch Git commits on demand."""
import os
from pathlib import Path
import re
import subprocess
import sys

if len(sys.argv) < 5:
    raise SystemExit("usage: wrapper tool-dir command --git-dir mirror ...")
tool = Path(sys.argv[1]).resolve(strict=True)
sys.path.insert(0, str(tool))
import aem002
import aem002_refresh

PUBLIC = "https://github.com/eleancorleone-png/DistillFlow.git"
REV = re.compile(r"([0-9a-f]{40})(?:\^\{tree\}|:.*)?\Z")
READ = frozenset(("ls-tree", "show", "ls-remote", "cat-file", "rev-parse", "diff-tree", "merge-base", "diff", "log"))
existing = aem002.git_output
requested = set()


def scoped_git(directory, *args):
    if not args or args[0] not in READ:
        raise OSError("unexpected command in fixed public Git reader")
    for arg in args[1:]:
        match = REV.fullmatch(arg)
        if not match:
            continue
        pin = match.group(1)
        try:
            existing(directory, "cat-file", "-e", pin + "^{commit}")
            continue
        except subprocess.CalledProcessError:
            pass
        if pin in requested or len(requested) >= 48:
            raise OSError("bounded public object fetch unavailable")
        requested.add(pin)
        if existing(directory, "remote", "get-url", "origin").decode().strip() != PUBLIC:
            raise OSError("unexpected public origin")
        # Source branch ancestry was fetched without depth truncation. Only
        # fetch detached objects for explicit fixed refs absent from that graph.
        subprocess.run(
            ["git", "-C", str(directory), "-c", "credential.helper=", "fetch", "--no-tags",
             "--filter=blob:none", "--depth=1", "origin", pin],
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}, check=True, timeout=25,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        existing(directory, "cat-file", "-e", pin + "^{commit}")
    return existing(directory, *args)


aem002.git_output = scoped_git
sys.argv = [sys.argv[0], *sys.argv[2:]]
raise SystemExit(aem002_refresh.main())
