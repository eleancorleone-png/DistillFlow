"""Check native MSVC COFF imports from exact Q04 components, not execute or link."""
import json
from pathlib import Path
import re
import subprocess
import sys

PORTS = {
    "q04-k.obj": ["df_q04_k_claim_capture_once_r1", "df_q04_k_read_raw_eof_once_r1",
                   "df_q04_k_verify_capture_origin_r1"],
    "q04-w.obj": ["df_q04_read33_acquire_verified_lease_r1", "df_q04_read33_confirm_verified_lease_r1"],
    "q04-overlapped.obj": ["df_q04_ovl_claim_existing_transport_r1"],
}
ANCHORS = {
    "q04-k.obj": "df_q04_k_capture_one_receipt_r1",
    "q04-w.obj": "df_q04_read33_once_r1",
    "q04-overlapped.obj": "df_q04_capture_overlapped_eof_once_r1",
}
ROW = re.compile(r"^\s*[0-9A-Fa-f]+\s+[0-9A-Fa-f]+\s+(\S+).*\bExternal\s+\|\s+(df_q04_\w+)(?:\s|$)")

def parse(output):
    undefined=set()
    defined=set()
    for line in output.splitlines():
        m=ROW.match(line)
        if not m:
            continue
        section,symbol=m.groups()
        if section=="UNDEF":
            undefined.add(symbol)
        elif section.startswith("SECT"):
            defined.add(symbol)
    if undefined & defined:
        raise ValueError("ambiguous object symbol ownership")
    return undefined,defined

def run(root):
    actual={}
    defs=set()
    for name,expected in PORTS.items():
        obj = root/name
        if not obj.is_file():
            raise ValueError("missing object-only compile output")
        p=subprocess.run(["dumpbin","/nologo","/symbols",str(obj)],stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE,timeout=20,check=True)
        if p.stderr:
            raise ValueError("unexpected dumpbin stderr")
        u,d=parse(p.stdout.decode("ascii",errors="replace"))
        if sorted(u)!=sorted(expected) or ANCHORS[name] not in d:
            raise ValueError("unresolved import set or expected component definition drift")
        defs|=d
        actual[name]=sorted(u)
    for symbols in actual.values():
        if set(symbols)&defs:
            raise ValueError("a production port must not be supplied by this closure")
    return {"schema":"df.w07.q04.native-import-gap.v1","compiled_objects":3,
            "link_attempted":False,"executables_started":0,
            "entrypoints_unbound":5,"lower_transport_port_unbound":1,"imports_by_object":actual,
            "admission":"HOLD_PROVIDERS_NOT_BOUND","approval":False,"dispatch":False,
            "original_host":False,"acceptance":False}

if __name__=="__main__":
    if sys.platform!="win32" or len(sys.argv)!=2:
        raise SystemExit("Windows object-compile CI only")
    print(json.dumps(run(Path(sys.argv[1]).resolve()),sort_keys=True))
