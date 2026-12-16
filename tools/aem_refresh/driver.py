"""Read-only adapter to locate exact public off-branch Git commits on demand."""
import os
import json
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
if sys.argv[2] == "diagnose":
    _, _, _, mirror, source, base = sys.argv
    packet = aem002.make_packet(at=source, base=base, read=aem002.git_transport(mirror))
    selected = {"code","severity","claim","disposition","status","kind","reason","path","task_id"}
    for name in ("diagnostics", "conflicts", "gaps"):
        items = packet.get(name, [])
        if not isinstance(items, list):
            continue
        for item in items[:80]:
            if isinstance(item, str):
                if re.fullmatch(r"[A-Za-z0-9_./# :+-]{1,300}", item):
                    print("AEM_DIAGNOSTIC", name, json.dumps({"safe_gap":item}, ensure_ascii=True))
                else:
                    print("AEM_DIAGNOSTIC", name, json.dumps({"nonpublic_or_unbounded_gap": True}))
                continue
            if not isinstance(item, dict):
                continue
            out = {k: v for k,v in item.items()
                   if k in selected and isinstance(v, str) and len(v) <= 180
                   and re.fullmatch(r"[A-Za-z0-9_./# -]+", v)}
            print("AEM_DIAGNOSTIC", name, json.dumps(out, ensure_ascii=True))
    raise SystemExit(0)
sys.argv = [sys.argv[0], *sys.argv[2:]]
raise SystemExit(aem002_refresh.main())
