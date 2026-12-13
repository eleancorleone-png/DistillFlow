"""Read-only Linux assembly check; --run-scope executes plain synthetic C."""
import pathlib
import re
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ABI = HERE.parent / "q04-nc05-native-fixed-entry-r1" / "nc05_native_fixed_port_r1.h"
WIRE = HERE.parent / "q04-nc05-ipc-client-r1" / "nc05_ipc_wire_r1.h"
CLIENT = HERE.parent / "q04-nc05-ipc-byte-read-r2" / "nc05_ipc_client_byte_r2.h"
INCLUDE = re.compile(r'^#include [<"](windows\.h|nc05_[^"]+\.h|sddl\.h|aclapi\.h)[>"]$', re.M)
CC = ["gcc", "-std=c11", "-pedantic-errors", "-Wall", "-Wextra", "-Wconversion",
      "-Wshadow", "-Werror", "-O1", "-x", "c"]


def flatten(source):
    seen = set()
    def inject(name):
        if name in seen:
            return ""
        seen.add(name)
        if name in ("sddl.h", "aclapi.h"):
            return ""
        loc = {"windows.h": HERE / "windows_shape_only.h",
               "nc05_native_fixed_port_r1.h": ABI, "nc05_ipc_wire_r1.h": WIRE,
               "nc05_ipc_client_byte_r2.h": CLIENT}.get(name, HERE / name)
        return INCLUDE.sub(lambda m: inject(m.group(1)), loc.read_text(encoding="ascii"))
    return inject(source)


def to_asm(body):
    return subprocess.run(CC + ["-S", "-o", "-", "-"], input=body, check=True,
                          text=True, stdout=subprocess.PIPE, timeout=15).stdout


def check():
    role = flatten("nc05_dual_witness_windows_r1.c")
    carrier = '#define _WIN64\n#define DF_DUAL_OWNER_SID_W L"S-1-5-21-1-2-3-1001"\n'
    carrier += flatten("nc05_dual_test_carrier_r1.c")
    server = to_asm("#define DF_DUAL_SERVER_BUILD\n"+role)
    client = to_asm("#define DF_DUAL_CLIENT_BUILD\n"+role)
    reader = to_asm(carrier)
    publisher = to_asm("#define DF_DUAL_CARRIER_PUBLISHER_BUILD\n"+carrier)
    assert "CreateNamedPipeW" in server and "CreateNamedPipeW" not in client
    assert "df_nc05_native_attempt_frozen_fixture_once_r1" in client
    assert "CreateFileMappingW" in publisher and "CreateFileMappingW" not in reader
    assert "OpenFileMappingW" in reader and "OpenFileMappingW" not in publisher
    for object_asm in (server, client, reader, publisher):
        for forbidden in ("CreateProcess", "OpenProcess@", "DuplicateHandle", "ImpersonateNamedPipeClient",
                          "nc05_controller_receive_once", "nc05_control_", "sqlite3_"):
            assert forbidden not in object_asm
    print("DUAL_SOURCE_SHAPE 4/4; not Windows SDK, link/runtime unverified",flush=True)


def main(args):
    if args not in ([], ["--run-scope"]):
        raise SystemExit("usage: run_dual_witness_linux_r1.py [--run-scope]")
    check()
    if args:
        with tempfile.TemporaryDirectory(prefix="nc05-dual-scope-",dir="/tmp") as tmp:
            executable=pathlib.Path(tmp) / "scope"
            test=flatten("test_dual_witness_scope_r1.c")
            subprocess.run(CC + ["-o",str(executable),"-"],input=test,text=True,check=True,timeout=15)
            subprocess.run([str(executable)],check=True,timeout=10)


if __name__=="__main__":
    main(sys.argv[1:])
