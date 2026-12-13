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

def check(root, specs):
    available, imports, by_object = set(), set(), {}
    for filename,(wanted_defs,wanted_refs) in specs.items():
        d,u=symbols(root/filename)
        if d != wanted_defs or u != wanted_refs or d & available:
            raise ValueError(f"{filename} does not match Q04 symbol spec: {sorted(d)}, {sorted(u)}")
        available.update(d)
        imports.update(u)
        by_object[filename]={"defines":sorted(d),"imports":sorted(u)}
    return dict(available=available, imports=imports, by_object=by_object)

SPECS={
  "q04-context.obj": ({"df_q04_k_capture_context_once_r1"},
     {"df_q04_k_verify_capture_origin_context_r1","df_q04_k_claim_capture_once_context_r1",
      "df_q04_k_pr44_read_once_r1"}),
  "q04-holder.obj": ({"df_q04_k_pr44_read_once_r1","df_q04_k_pr44_try_reap_once_cut_r1",
      "df_q04_k_pr44_retire_after_private_disposition_r1"},
     {"df_q04_capture_overlapped_eof_once_r1","df_q04_ovl_try_reap_r1","df_q04_ovl_retire_private_r1"}),
  "q04-ovl.obj": ({"df_q04_capture_overlapped_eof_once_r1","df_q04_ovl_try_reap_r1",
      "df_q04_ovl_retire_private_r1"},{"df_q04_ovl_claim_existing_transport_r1"}),
}
EXPECTED_EXTERNAL={"df_q04_k_verify_capture_origin_context_r1",
    "df_q04_k_claim_capture_once_context_r1","df_q04_ovl_claim_existing_transport_r1"}

if __name__=="__main__":
    if sys.platform!="win32" or len(sys.argv)!=2:
        raise SystemExit("Windows object audit only")
    result=check(Path(sys.argv[1]),SPECS)
    external=result["imports"]-result["available"]
    if external!=EXPECTED_EXTERNAL:
        raise SystemExit("Unexpected unresolved Q04 symbol boundary")
    print(json.dumps(dict(schema="df.w07.q04.explicit-carrier-object.v1",
        compiled_objects=3,object_symbols=result["by_object"],
        unresolved_q04=sorted(external),candidate_linked=False,candidate_executed=False,
        production_ports_bound=0,original_host_accessed=False,acceptance=False),sort_keys=True))
