"""Compile sources to assembly and optionally execute only fake-OS C tests.
Production native binaries/Windows/process or named pipe endpoints are not used.
Default is read-only assembly checking; --run-witness uses a new /tmp directory.
"""
import pathlib
import re
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
CLIENT = HERE.parent / "q04-nc05-ipc-client-r1"
CORE = HERE.parent / "q04-nc05-native-fixed-entry-r1"
REPO_INCLUDE = re.compile(r'^#include [<"](windows\.h|nc05_[^"]+\.h)[>"]$', re.M)
CC = ["gcc", "-std=c11", "-pedantic-errors", "-Wall", "-Wextra",
      "-Wconversion", "-Wshadow", "-Werror", "-O1", "-x", "c"]
LINUX_ATOMIC_WITNESS = r"""
LONG InterlockedCompareExchange(volatile LONG *ptr,LONG desired,LONG equal) {
    LONG value = *ptr;
    if (value == equal) *ptr = desired;
    return value;
}
"""


def translate(test):
    seen = set()

    def read(name):
        if name in seen:
            return ""
        seen.add(name)
        path = {
            "windows.h": HERE / "nc05_ipc_lender_mock_win_r1.h",
            "nc05_native_fixed_port_r1.h": CORE / "nc05_native_fixed_port_r1.h",
            "nc05_ipc_client_r1.h": CLIENT / "nc05_ipc_client_r1.h",
            "nc05_ipc_wire_r1.h": CLIENT / "nc05_ipc_wire_r1.h",
        }.get(name, HERE / name)
        return REPO_INCLUDE.sub(lambda match: read(match.group(1)), path.read_text(encoding="ascii"))

    prod = read("nc05_ipc_native_lender_r1.c")
    if not test:
        return prod
    return "#define DF_NC05_IPC_LENDER_TEST_R1\n" + prod + "\n" + read("test_nc05_ipc_native_lender_r1.c")


def asm(source):
    return subprocess.run(CC + ["-S", "-o", "-", "-"], input=source, check=True,
                          stdout=subprocess.PIPE, text=True, timeout=15).stdout


def check(real, witness):
    lender = "df_nc05_ipc_borrow_verified_controller_channel_r1"
    assert lender in real and lender not in witness
    assert "CreateFileW" in real and "CreateFileW" not in witness
    for port in ("df_nc05_trusted_borrow_controller_enrollment_r1",
                 "df_nc05_trusted_confirm_controller_enrollment_r1"):
        assert port in real and port not in witness and not re.search(r"\.globl\s+" + port, real)
    for unexpected in ("WaitNamedPipe", "CreateNamedPipe", "CreateProcess", "TransactNamedPipe",
                       "WriteFile", "SetSecurityInfo", "sqlite3_", "ImpersonateNamedPipeClient",
                       "OpenProcess@", "df_nc05_native_attempt_frozen_fixture_once_r1"):
        assert unexpected not in real and unexpected not in witness


def main(argv):
    if argv not in ([], ["--run-witness"]):
        raise SystemExit("usage: run_nc05_lender_linux_witness_r1.py [--run-witness]")
    prod, witness = translate(False), translate(True)
    check(asm(prod), asm(witness))
    print("LENDER_SOURCE_SHAPE 2/2; Linux declarations only", flush=True)
    if argv:
        with tempfile.TemporaryDirectory(prefix="nc05-lender-cloud-test-", dir="/tmp") as tmp:
            exe = pathlib.Path(tmp) / "witness"
            subprocess.run(CC + ["-o", str(exe), "-"], input=witness + LINUX_ATOMIC_WITNESS,
                           text=True, check=True, timeout=15)
            subprocess.run([str(exe)], check=True, timeout=10)


if __name__ == "__main__":
    main(sys.argv[1:])
