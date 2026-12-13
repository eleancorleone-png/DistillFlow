"""Audit three Windows COFF files; do not link or run a candidate."""
import json
from pathlib import Path
import re
import subprocess
import sys

ROW = re.compile(r"^\s*[0-9A-Fa-f]+\s+[0-9A-Fa-f]+\s+(\S+).*\bExternal\s+\|\s+(df_q04_\w+)(?:\s|$)")

def symbols(path):
    if not path.is_file():
        raise ValueError("Missing compiled object")
    proc = subprocess.run(["dumpbin", "/nologo", "/symbols", str(path)],
                          capture_output=True, check=True, timeout=20)
    if proc.stderr:
        raise ValueError("Unexpected dumpbin diagnostics")
    defined, undefined = set(), set()
    for line in proc.stdout.decode("ascii", errors="replace").splitlines():
        match = ROW.match(line)
        if match:
            section, name = match.groups()
            if section == "UNDEF":
                undefined.add(name)
            elif section.startswith("SECT"):
                defined.add(name)
    if defined & undefined:
        raise ValueError("Inconsistent object symbols")
    return defined, undefined


if __name__=="__main__":
    if sys.platform!="win32" or len(sys.argv)!=2:
        raise SystemExit("Windows object audit only")
    path=Path(sys.argv[1])
    defined,unresolved=symbols(path)
    if defined!={"df_q04_read33_once_r2","df_q04_read33_wipe_r2"} or unresolved != {
        "df_q04_read33_acquire_verified_lease_r1","df_q04_read33_confirm_verified_lease_r1",
        "df_q04_read33_consume_and_read_r2"}:
        raise SystemExit(f"Unexpected W effect symbol boundary: {defined} {unresolved}")
    raw=subprocess.run(["dumpbin","/nologo","/symbols",str(path)],check=True,
                       capture_output=True,timeout=20).stdout.decode("ascii",errors="replace")
    if re.search(r"\|\s+(?:__imp_)?(?:ReadFile(?:Ex)?|CreateFile[A-Z0-9]*|ReOpenFile)(?:\s|$)",raw):
        raise SystemExit("Direct read or open import is present")
    print(json.dumps(dict(schema="df.w07.q04.w-effect-abi.v1",objects=1,
        undefined=sorted(unresolved),direct_read_open_imports=0,linked=False,
        executed=False,providers_bound=0),sort_keys=True))

