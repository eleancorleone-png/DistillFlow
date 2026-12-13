"""Inspect a native dormant adapter object without linking or launching it."""
import json
from pathlib import Path
import re
import subprocess
import sys

ROW = re.compile(r"^\s*[0-9A-Fa-f]+\s+[0-9A-Fa-f]+\s+(\S+).*\bExternal\s+\|\s+(df_q04_\w+)(?:\s|$)")
EXPECTED_IMPORTS = {
    "df_q04_capture_overlapped_eof_once_r1",
    "df_q04_ovl_try_reap_r1",
    "df_q04_ovl_retire_private_r1",
}
EXPECTED_EXPORTS = {
    "df_q04_k_pr44_read_once_r1",
    "df_q04_k_pr44_try_reap_once_cut_r1",
    "df_q04_k_pr44_retire_after_private_disposition_r1",
}

def main():
    if sys.platform != "win32" or len(sys.argv) != 2:
        raise SystemExit("Windows object audit only")
    path = Path(sys.argv[1])
    if not path.is_file():
        raise SystemExit("Missing compiled object")
    proc = subprocess.run(["dumpbin", "/nologo", "/symbols", str(path)],
                          capture_output=True, check=True, timeout=20)
    if proc.stderr:
        raise SystemExit("Unexpected dumpbin diagnostics")
    undefined, defined = set(), set()
    for line in proc.stdout.decode("ascii", errors="replace").splitlines():
        match = ROW.match(line)
        if match:
            section, symbol = match.groups()
            if section == "UNDEF":
                undefined.add(symbol)
            elif section.startswith("SECT"):
                defined.add(symbol)
    if undefined != EXPECTED_IMPORTS or defined != EXPECTED_EXPORTS:
        raise SystemExit(f"Unexpected Q04 symbol boundary: {sorted(undefined)} / {sorted(defined)}")
    print(json.dumps({
        "schema": "df.w07.q04.k-pr44-object.v1",
        "compiled_objects": 1, "imports": sorted(undefined), "defines": sorted(defined),
        "link_attempted": False, "executables_started": 0,
        "authority_bound": False, "original_host": False, "acceptance": False,
    }, sort_keys=True))

if __name__ == "__main__":
    main()
