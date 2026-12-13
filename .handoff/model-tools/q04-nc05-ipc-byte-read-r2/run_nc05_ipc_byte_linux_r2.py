"""Source-shape and optional synthetic-only C run for the paired R2 replacements.
Default invocation writes no executable. --run-witness requires approved /tmp.
Does not use original Windows, physical pipes, controller, or private storage.
"""
import pathlib
import re
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ABI = HERE.parent / "q04-nc05-native-fixed-entry-r1" / "nc05_native_fixed_port_r1.h"
R1_WIRE = HERE.parent / "q04-nc05-ipc-client-r1" / "nc05_ipc_wire_r1.h"
INCLUDE = re.compile(r'^#include [<"](windows\.h|nc05_[^"]+\.h)[>"]$', re.M)
CC = ["gcc", "-std=c11", "-pedantic-errors", "-Wall", "-Wextra", "-Wconversion",
      "-Wshadow", "-Werror", "-O1", "-x", "c"]
WITNESS_ATOMICS = r"""
LONG InterlockedCompareExchange(volatile LONG *p,LONG desired,LONG equal) {
    LONG value = *p;
    if (value == equal) *p = desired;
    return value;
}
LONG InterlockedExchange(volatile LONG *p,LONG desired) {
    LONG value = *p;
    *p = desired;
    return value;
}
"""


def translate(part, test):
    seen = set()

    def inject(name):
        if name in seen:
            return ""
        seen.add(name)
        file = {"windows.h": HERE / "nc05_ipc_byte_windows_shape_r2.h",
                "nc05_native_fixed_port_r1.h": ABI, "nc05_ipc_wire_r1.h": R1_WIRE}.get(name, HERE / name)
        return INCLUDE.sub(lambda match: inject(match.group(1)), file.read_text(encoding="ascii"))

    source = inject(f"nc05_ipc_{part}_byte_r2.c")
    if not test:
        return source
    macro = "DF_NC05_IPC_SYNTHETIC_TEST_R1" if part == "client" else "DF_NC05_IPC_LENDER_TEST_R1"
    return f"#define {macro}\n" + source + "\n" + inject(f"test_nc05_ipc_byte_{part}_r2.c")


def assembly(source):
    return subprocess.run(CC + ["-S", "-o", "-", "-"], check=True, input=source,
                          text=True, stdout=subprocess.PIPE, timeout=15).stdout


def check(product, witness, part):
    common_deny = ["SetNamedPipeHandleState", "TransactNamedPipe", "CallNamedPipe",
                   "WaitNamedPipe", "OpenProcessToken", "CreateProcess", "sqlite3_"]
    for symbol in common_deny:
        assert symbol not in product and symbol not in witness
    if part == "client":
        assert "df_nc05_native_attempt_frozen_fixture_once_r1" in product
        assert "df_nc05_native_attempt_frozen_fixture_once_r1" not in witness
        assert "WriteFile" in product and "ReadFile" in product and "CreateFileW" not in product
    else:
        assert "CreateFileW" in product and "WriteFile" not in product and "ReadFile" not in product
        for port in ("borrow", "confirm"):
            name = f"df_nc05_trusted_{port}_controller_enrollment_byte_r2"
            assert name in product and name not in witness and not re.search(r"\.globl\s+" + name, product)


def main(argv):
    if argv not in ([], ["--run-witness"]):
        raise SystemExit("usage: run_nc05_ipc_byte_linux_r2.py [--run-witness]")
    fixtures = {}
    for part in ("client", "lender"):
        source, fixture = translate(part, False), translate(part, True)
        check(assembly(source), assembly(fixture), part)
        fixtures[part] = fixture
    print("R2_BYTE_SOURCE_SHAPE 4/4; Linux synthetic declarations only", flush=True)
    if argv:
        with tempfile.TemporaryDirectory(prefix="nc05-byte-r2-linux-", dir="/tmp") as tmp:
            for part, fixture in fixtures.items():
                executable = pathlib.Path(tmp) / part
                subprocess.run(CC + ["-o", str(executable), "-"], input=fixture + WITNESS_ATOMICS,
                               text=True, check=True, timeout=15)
                subprocess.run([str(executable)], check=True, timeout=10)


if __name__ == "__main__":
    main(sys.argv[1:])
