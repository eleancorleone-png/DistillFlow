"""Compile and execute FIXTURE-ONLY client with fake Win32 APIs on Linux.
No named pipe, controller, keys, SQLite, Windows SDK or deployment.
Requires an approved writable cloud temp directory. Run: python3 -B run_witness_on_linux.py
"""
import pathlib
import subprocess
import tempfile

from verify_nc05_ipc_source_shape import translate

# Single-thread fixture. Production Interlocked semantics are NOT tested here.
LINUX_WITNESS_ATOMICS = r"""
LONG InterlockedCompareExchange(volatile LONG *ptr, LONG desired, LONG equal)
{
    LONG value = *ptr;
    if (value == equal) *ptr = desired;
    return value;
}

LONG InterlockedExchange(volatile LONG *ptr, LONG next)
{
    LONG value = *ptr;
    *ptr = next;
    return value;
}
"""


def run():
    with tempfile.TemporaryDirectory(prefix="nc05-ipc-cloud-test-", dir="/tmp") as directory:
        exe = pathlib.Path(directory) / "test"
        subprocess.run(
            ["gcc", "-std=c11", "-pedantic-errors", "-Wall", "-Wextra", "-Wconversion",
             "-Wshadow", "-Werror", "-O1", "-x", "c", "-o", str(exe), "-"],
            input=translate(True) + LINUX_WITNESS_ATOMICS, text=True, check=True, timeout=15,
        )
        subprocess.run([str(exe)], check=True, timeout=10)


if __name__ == "__main__":
    run()
