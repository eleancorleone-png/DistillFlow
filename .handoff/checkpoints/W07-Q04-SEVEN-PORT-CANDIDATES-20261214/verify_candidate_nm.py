#!/usr/bin/env python3
"""Candidate-only nm evidence join. Not a linker, preflight, or authority."""
import collections
import json
from pathlib import Path
import re
import sys

EXPECTED = {
    "control": {
        "df_nc05_control_enter_r1", "df_nc05_control_current_r1",
        "df_nc05_control_fixed_fixture_only_r1", "df_nc05_control_leave_r1",
    },
    "server": {
        "df_nc05_server_begin_r1", "df_nc05_server_still_current_r1",
        "df_nc05_server_end_r1",
    },
}
P = re.compile(r"^(?:[0-9a-fA-F]+\s+)?([TUW])\s+(\w+)$")


def nm_rows(path):
    payload=Path(path).read_text(encoding="ascii")
    if len(payload)>65536:
        raise ValueError("oversized symbol inventory")
    out=[]
    for row in payload.splitlines():
        m=P.fullmatch(row.strip())
        if m:
            out.append(m.groups())
    return out


def inspect(control, server):
    groups={"control":control,"server":server}
    report={}
    for group, lines in groups.items():
        exports=collections.Counter(n for typ,n in lines if typ in {"T","W"})
        strong={n for typ,n in lines if typ=="T"}
        weak={n for typ,n in lines if typ=="W"}
        missing=sorted(EXPECTED[group]-strong)
        duplicates=sorted(n for n,c in exports.items() if c!=1)
        forbidden=sorted((set(exports)&(EXPECTED["control"]|EXPECTED["server"]))-EXPECTED[group])
        undefined=sorted({n for typ,n in lines if typ=="U"}-strong)
        report[group]=dict(strong_expected=len(EXPECTED[group]&strong),missing=missing,
            duplicated=duplicates,wrong_group=forbidden,weak_expected=sorted(weak&EXPECTED[group]),
            remaining_dependencies=undefined,
            extra_global_exports=sorted(set(exports)-EXPECTED[group]),
            clean_shapes=not (missing or duplicates or forbidden or weak&EXPECTED[group] or set(exports)-EXPECTED[group]))
    common=sorted(({n for typ,n in control if typ in {"T","W"}})&({n for typ,n in server if typ in {"T","W"}}))
    return dict(state="HOLD_NO_COMMISSIONED_PROVIDERS",symbol_shapes=report,common_exports=common,
                candidate_symbols_checked=all(v["clean_shapes"] for v in report.values()) and not common,
                native_link=False,acceptance=False,pipe_allowed=False,effect_allowed=False)


if __name__=="__main__":
    if len(sys.argv)!=3:
        raise SystemExit("Usage: verify_candidate_nm.py CONTROL_NM SERVER_NM")
    print(json.dumps(inspect(nm_rows(sys.argv[1]),nm_rows(sys.argv[2])),indent=2,sort_keys=True))
