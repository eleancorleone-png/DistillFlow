"""Independent installed witness for DF6-W06-INSTALLED-EXPLICIT-TASK-PIPE-084."""
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

MAX_INPUT = 8192  # fixed 083 selected_task_intent input limit
MAX_RESPONSE = 96 * 1024  # fixed 083 selected_task_intent packet limit
SAFETY = dict(dispatch=False, release=False, execution_eligible=False,
              formal_acceptance=False)
HOLD = dict(SAFETY, status="HOLD", reason="TASK_INTENT_UNAVAILABLE")
PIPE = ["--stdin"]


def require(condition, label):
    if not condition:
        raise AssertionError(label)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def directory_snapshot(root):
    return {p.relative_to(root).as_posix():
            ("directory", None) if p.is_dir() else ("file", digest(p.read_bytes()))
            for p in root.rglob("*")}


def packet(run, code, label):
    require(run.returncode == code and not run.stderr, label + ": exit or stderr")
    require(0 < len(run.stdout) <= MAX_RESPONSE, label + ": response bound")
    require(len(run.stdout.splitlines()) == 1, label + ": single response")
    result = json.loads(run.stdout)
    require(type(result) is dict and all(result.get(k) is v for k, v in SAFETY.items()),
            label + ": safety")
    return result


def refused(run, label):
    require(packet(run, 2, label) == HOLD, label + ": exact HOLD/no partial packet")


def windows_observer():
    class Entry(ctypes.Structure):
        _fields_ = [
            ("size", wintypes.DWORD), ("usage", wintypes.DWORD), ("pid", wintypes.DWORD),
            ("heap", ctypes.c_size_t), ("module", wintypes.DWORD), ("threads", wintypes.DWORD),
            ("parent", wintypes.DWORD), ("priority", wintypes.LONG), ("flags", wintypes.DWORD),
            ("name", wintypes.WCHAR * 260),
        ]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    snapshot = kernel.CreateToolhelp32Snapshot
    snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    snapshot.restype = wintypes.HANDLE
    open_process = kernel.OpenProcess
    open_process.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    open_process.restype = wintypes.HANDLE
    wait = kernel.WaitForSingleObject
    wait.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    wait.restype = wintypes.DWORD
    close = kernel.CloseHandle
    close.argtypes = [wintypes.HANDLE]
    close.restype = wintypes.BOOL
    first = kernel.Process32FirstW
    next_process = kernel.Process32NextW
    for api in (first, next_process):
        api.argtypes = [wintypes.HANDLE, ctypes.POINTER(Entry)]
        api.restype = wintypes.BOOL

    def children(parent_pid):
        handle = snapshot(2, 0)
        require(handle not in (None, ctypes.c_void_p(-1).value), "Toolhelp snapshot unavailable")
        try:
            entry = Entry()
            entry.size = ctypes.sizeof(entry)
            more = first(handle, ctypes.byref(entry))
            require(more, "Toolhelp first entry unavailable")
            pids = []
            while more:
                if entry.parent == parent_pid:
                    pids.append(entry.pid)
                more = next_process(handle, ctypes.byref(entry))
            return pids
        finally:
            close(handle)

    def observe(parent_pid):
        for pid in children(parent_pid):
            handle = open_process(0x100000, False, pid)  # SYNCHRONIZE only
            if handle:
                if wait(handle, 0) == 258 and pid in children(parent_pid):
                    return lambda: wait(handle, 0) == 0, lambda: close(handle)
                close(handle)
        return None

    return observe


def linux_observer(parent_pid):
    listing = Path(f"/proc/{parent_pid}/task/{parent_pid}/children")
    try:
        children = listing.read_text(encoding="ascii").split()
    except FileNotFoundError:
        return None

    def identity(stat):
        # /proc/PID/stat following comm: state, ppid, …, starttime (field 22).
        try:
            fields = stat.read_text(encoding="ascii").rsplit(")", 1)[1].split()
        except FileNotFoundError:
            return None
        return fields[0], fields[1], fields[19]

    for pid in children:
        stat = Path(f"/proc/{pid}/stat")
        state = identity(stat)
        if state is not None and state[0] != "Z" and state[1] == str(parent_pid):
            started = state[2]

            def gone():
                current = identity(stat)
                return current is None or current[2] != started

            return gone, lambda: None
    return None


def observe_stall(cmd, working, raw, observe):
    # Popen is the actual unmodified launcher. Leave the producer end open after
    # a real, valid prefix. Test output files are outside both working scopes;
    # unlike parent's worker pipes, they cannot keep the outer wait alive.
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        start = time.monotonic()
        child = subprocess.Popen(cmd + PIPE, cwd=working, stdin=subprocess.PIPE,
                                 stdout=out, stderr=err)
        observed = None
        try:
            child.stdin.write(raw[:5])
            child.stdin.flush()
            while child.poll() is None and time.monotonic() - start < 3:
                observed = observe(child.pid)
                if observed:
                    break
                time.sleep(0.02)
            require(observed is not None, "live actual direct worker not observed")
            time.sleep(0.15)
            # Withhold EOF after completing a valid request: partial input alone
            # and a complete prefix without EOF must not produce an UNSENT.
            child.stdin.write(raw[5:])
            child.stdin.flush()
            require(out.tell() == 0 and err.tell() == 0, "output while writer still open")
            child.wait(timeout=max(0.05, 8 - (time.monotonic() - start)))
            elapsed = time.monotonic() - start
            require(4 <= elapsed <= 8, "natural outer timeout not near 5-second deadline")
            require(not child.stdin.closed and observed[0](),
                    "actual observed direct worker not gone at outer exit before producer EOF")
            out.seek(0)
            err.seek(0)
            result = subprocess.CompletedProcess(cmd + PIPE, child.returncode,
                                                 out.read(MAX_RESPONSE + 1), err.read(1))
            refused(result, "open slow producer at absolute deadline")
            return round(elapsed * 1000)
        finally:
            child.stdin.close()
            if child.poll() is None:
                try:
                    child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait(timeout=2)
            if observed:
                observed[1]()


def main():
    require(len(sys.argv) == 3, "expected INSTALLED_ROOT SCRATCH_PARENT")
    install = Path(sys.argv[1]).resolve(strict=True)
    scratch_parent = Path(sys.argv[2]).resolve(strict=True)
    launch = install / "preview" / "launch.py"
    require(launch.is_file(), "installed launcher unavailable")
    if os.name == "nt":
        require(ctypes.windll.shell32.IsUserAnAdmin() == 0,
                "witness requires ordinary unprivileged Windows user")
        platform = "windows"
        observe = windows_observer()
    elif sys.platform == "linux":
        require(os.geteuid() != 0, "witness requires non-root Linux user")
        platform = "linux"
        observe = linux_observer
    else:
        raise AssertionError("unsupported witness OS")

    cmd = [sys.executable, "-I", "-B", "-S", str(launch), "task-intent-prepare"]
    legal = (
        "Goal: Summarize the café exhibit inventory.\nRequirement: Preserve 17 entries.\n"
        .encode("utf-8"),
        "Goal: 核对样例票据。\r\nRequirement: Retain the label Å.\r\n".encode("utf-8"),
    )
    clarify = b"Goal: Reconcile two synthetic labels.\nAmbiguity: Which label is current?\n"
    with tempfile.TemporaryDirectory(prefix="df084-", dir=scratch_parent) as temp:
        root = Path(temp).resolve()
        require(install not in root.parents, "scratch must not be inside installation")
        ordinary = root / "ordinary"
        ordinary.mkdir()
        working = root / "managed"
        working.mkdir()
        (working / ".distillflow").mkdir()
        (working / ".distillflow" / "sentinel").write_bytes(b"synthetic marker\n")
        guarded = working / "ordinary.txt"
        guarded.write_bytes(legal[0])
        legal_files = []
        for i, raw in enumerate((*legal, clarify)):
            path = ordinary / f"selected-{i}.txt"
            path.write_bytes(raw)
            legal_files.append((path, raw))
        before = directory_snapshot(root)
        install_before = directory_snapshot(install)

        def run(options, raw=None, *, stdin=None):
            kwargs = {"stdin": stdin} if stdin is not None else {"input": raw}
            return subprocess.run(cmd + options, cwd=working, capture_output=True,
                                  timeout=12, check=False, **kwargs)

        def file_options(path, raw):
            return ["--file", str(path), "--sha256", digest(raw)]

        def pipe_identity(observed):
            return dict(schema="DF.W06.TASK.INTENT.PIPE/1",
                        source_kind="EXPLICIT_STDIN_PIPE",
                        observed_sha256=observed, independent_pin="NOT_PROVIDED")

        requests = []
        for path, raw in legal_files[:2]:
            by_file = packet(run(file_options(path, raw), stdin=subprocess.DEVNULL),
                             0, "same-installed legal pinned file oracle")
            require(by_file["status"] == "UNSENT" and by_file["selected_sha256"] == digest(raw)
                    and by_file["origin"] == "UNVERIFIED", "legacy file shape")
            by_pipe = packet(run(PIPE, raw), 0, "explicit pipe in managed working directory")
            expected = dict(by_file)
            del expected["selected_sha256"]
            expected.update(pipe_identity(digest(raw)))
            require(by_pipe == expected, "native W06 parity and distinct unverified pipe identity")
            requests.append(by_pipe["instruction_request"]["sha256"])
        require(len(set(requests)) == 2, "distinct authored tasks unexpectedly matched")

        path, raw = legal_files[2]
        by_file = packet(run(file_options(path, raw), stdin=subprocess.DEVNULL),
                         2, "legacy file clarification")
        require(by_file["status"] == "CLARIFY" and by_file.get("clarification_ranges"),
                "real legacy clarification ranges")
        by_pipe = packet(run(PIPE, raw), 2, "actual pipe clarification")
        require(by_pipe == dict(by_file, **pipe_identity(digest(raw))) and
                "instruction_request" not in by_pipe, "clarification parity and no request")

        refused(run(file_options(guarded, legal[0]), stdin=subprocess.DEVNULL),
                "same pinned bytes under managed marker refused")
        with legal_files[0][0].open("rb") as file_stdin:
            refused(run(PIPE, stdin=file_stdin), "ordinary file handle as stdin")
        refused(run(PIPE, stdin=subprocess.DEVNULL), "unknown or device stdin")
        if platform == "linux":
            import socket
            peer, other = socket.socketpair()
            with peer, other:
                refused(run(PIPE, stdin=peer), "socket stdin")

        for label, options, raw in (
                ("duplicate stdin", PIPE * 2, legal[0]),
                ("mixed file and stdin", PIPE + file_options(*legal_files[0]), legal[0]),
                ("stdin fake value", ["--stdin=1"], legal[0]),
                ("empty pipe EOF", PIPE, b""),
                ("oversized pipe", PIPE, b"A" * (MAX_INPUT + 1)),
                ("malformed UTF-8 pipe", PIPE, b"Goal: bad \xc3\x28\n"),
                ("incomplete UTF-8 at EOF", PIPE, b"Goal: bad \xe2\x82"),
                ("BOM pipe", PIPE, b"\xef\xbb\xbf" + legal[0]),
            ):
            refused(run(options, raw), label)

        elapsed_ms = observe_stall(cmd, working, legal[0], observe)
        require(before == directory_snapshot(root), "scratch/managed/original state changed")
        require(install_before == directory_snapshot(install), "installed state changed")

    print(json.dumps(dict(status="INSTALLED_EXPLICIT_TASK_PIPE_PASS_084",
                          platform=platform, ordinary_or_nonroot=True,
                          formal_acceptance=False, native_request_sha256=requests,
                          independent_pin="NOT_PROVIDED", provenance="UNVERIFIED",
                          actual_open_producer_deadline_ms=elapsed_ms,
                          direct_worker_gone_at_outer_exit_before_eof=True,
                          original_file_guard_preserved=True,
                          installed_and_witness_state_unchanged=True),
                     sort_keys=True))


if __name__ == "__main__":
    main()
