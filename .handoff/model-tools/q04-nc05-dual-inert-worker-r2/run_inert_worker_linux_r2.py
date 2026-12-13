"""Strict Linux declaration-shape compile; --run-join executes only plan join."""
import pathlib
import re
import subprocess
import sys
import tempfile

HERE=pathlib.Path(__file__).resolve().parent
MODEL_TOOLS=HERE.parent
DUAL=MODEL_TOOLS/"q04-nc05-dual-principal-witness-r1"
ABI=MODEL_TOOLS/"q04-nc05-native-fixed-entry-r1"/"nc05_native_fixed_port_r1.h"
WIRE=MODEL_TOOLS/"q04-nc05-ipc-client-r1"/"nc05_ipc_wire_r1.h"
IPC=MODEL_TOOLS/"q04-nc05-ipc-byte-read-r2"/"nc05_ipc_client_byte_r2.h"
INC=re.compile(r'^#include [<"](windows\.h|nc05_[^"]+\.h|aclapi\.h|sddl\.h)[>"]$',re.M)
CC=["gcc","-std=c11","-pedantic-errors","-Wall","-Wextra","-Wconversion",
    "-Wshadow","-Werror","-O1","-x","c"]
FAKE='#define _WIN64\n#define DF_DUAL_OWNER_SID_W L"S-1-5-21-1-2-3-1001"\n'

def translate(entry,test=False):
    seen=set()
    def inject(name):
        if name in seen or name in ("aclapi.h","sddl.h"):
            return ""
        seen.add(name)
        source={"windows.h":HERE/"inert_windows_shape_only_r2.h",
                "nc05_native_fixed_port_r1.h":ABI,"nc05_ipc_wire_r1.h":WIRE,
                "nc05_ipc_client_byte_r2.h":IPC,
                "nc05_dual_witness_r1.h":DUAL/"nc05_dual_witness_r1.h",
                "nc05_dual_witness_policy_r1.h":DUAL/"nc05_dual_witness_policy_r1.h"}.get(name,HERE/name)
        return INC.sub(lambda m:inject(m.group(1)),source.read_text(encoding="ascii"))
    if test:
        return FAKE + "#define df_dual_inert_stage_wait_r2 inert_unlinked_test_only\n" \
             "#define df_dual_inert_stage_matches_plan_r2 inert_join_witness_test_only\n" \
             + inject("nc05_dual_inert_stage_r2.c") + "\n" + inject("test_inert_plan_join_r2.c")
    if entry=="WORKER":
        return FAKE+inject("nc05_dual_inert_stage_r2.c")
    return FAKE+f"#define DF_DUAL_{entry}_BUILD\n"+inject("nc05_dual_witness_staged_r2.c")

def asm(src):
    return subprocess.run(CC+["-S","-o","-","-"],input=src,text=True,check=True,
                          stdout=subprocess.PIPE,timeout=15).stdout

def main(args):
    if args not in ([],["--run-join"]):
        raise SystemExit("usage: run_inert_worker_linux_r2.py [--run-join]")
    body,s,c,test=(asm(translate("WORKER")),asm(translate("SERVER")),
                  asm(translate("CLIENT")),asm(translate("WORKER",True)))
    for forbidden in ("CreateProcessWithLogon", "CreateProcess@", "DuplicateHandle",
                      "AdjustTokenPrivileges", "OpenProcess@", "CreateFileMapping", "ResetEvent"):
        assert forbidden not in body
    for expected in ("OpenProcessToken", "GetCurrentProcess", "GetSecurityInfo", "SetEvent"):
        assert expected in body
    for role in (s,c):
        assert "df_dual_inert_stage_wait_r2" in role and "df_dual_inert_stage_matches_plan_r2" in role
    assert re.search(r"\.globl\s+inert_join_witness_test_only\b",test)
    assert not re.search(r"\.globl\s+df_dual_inert_stage_matches_plan_r2\b",test)
    print("INERT_WORKER_SOURCE_SHAPE 4/4; no Windows SDK or execution",flush=True)
    if args:
        with tempfile.TemporaryDirectory(prefix="nc05-inert-join-",dir="/tmp") as dst:
            test_bin=pathlib.Path(dst)/"witness"
            subprocess.run(CC+["-ffunction-sections","-fdata-sections","-Wl,--gc-sections",
                              "-o",str(test_bin),"-"],input=translate("WORKER",True),
                           check=True,text=True,timeout=15)
            subprocess.run([str(test_bin)],check=True,timeout=10)

if __name__=="__main__":
    main(sys.argv[1:])
