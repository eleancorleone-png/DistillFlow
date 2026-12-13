"""Offline source proof only: flatten using the archived Linux feature declarations,
send to GCC, and audit emitted symbols. No executable, Win32 I/O or host changes.
Run from this directory: python3 -B verify_nc05_ipc_source_shape.py
"""
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
PINNED_ABI = HERE.parent / "q04-nc05-native-fixed-entry-r1" / "nc05_native_fixed_port_r1.h"
REPO_INCLUDE = re.compile(r'^#include [<"](windows\.h|nc05_[^"]+\.h)[>"]$', re.M)


def translate(witness):
    seen = set()

    def include(name):
        if name in seen:
            return ""
        seen.add(name)
        path = {
            "windows.h": HERE / "nc05_ipc_windows_shape_only.h",
            "nc05_native_fixed_port_r1.h": PINNED_ABI,
        }.get(name, HERE / name)
        source = path.read_text(encoding="ascii")
        return REPO_INCLUDE.sub(lambda m: include(m.group(1)), source)

    c = include("nc05_ipc_client_r1.c")
    if witness:
        c = "#define DF_NC05_IPC_SYNTHETIC_TEST_R1\n" + c + "\n" + include("test_nc05_ipc_client_r1.c")
    return c


def assembly(witness):
    return subprocess.run(
        ["gcc", "-std=c11", "-pedantic-errors", "-Wall", "-Wextra", "-Wconversion",
         "-Wshadow", "-Werror", "-O1", "-x", "c", "-S", "-o", "-", "-"],
        input=translate(witness), stdout=subprocess.PIPE, text=True, check=True,
    ).stdout


if __name__ == "__main__":
    real, witness = assembly(False), assembly(True)
    effect = "df_nc05_native_attempt_frozen_fixture_once_r1"
    loan = "df_nc05_ipc_borrow_verified_controller_channel_r1"
    abi = r"(?m)^\s*\.globl\s+"
    assert re.search(abi + effect + r"$", real)
    assert loan in real and not re.search(abi + loan + r"$", real)
    assert "\tdf_nc05_ipc_witness_" not in real
    for symbol in ("TransactNamedPipe", "CancelIoEx", "GetOverlappedResultEx"):
        assert symbol in real and symbol not in witness
    for symbol in ("sqlite3_", "df_nc05_control_", "CreateFile", "CallNamedPipe", "CreateProcess", "ResumeThread"):
        assert symbol not in real and symbol not in witness
    assert effect not in witness and loan not in witness
    assert re.search(abi + "df_nc05_ipc_witness_attempt_r1" + r"$", witness)
    print("2/2 GCC assembly translations; release/fixture linkage and expected boundaries checked.")
