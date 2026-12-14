"""Private RT fixture endpoint. No grants, external locations or live traces."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile
from threading import Timer

SCOPE = b"22345678-1234-1234-1234-123456789abc 18446744073709551615 "
LOG = "fixture.returns"
STATUS = "fixture.status"
# Actual statuses are derived from the transcript, not chosen by the case.
# These are the test oracle for the nine tail cases and eight supervisor cases.
EXPECTED = {
    "1": b"DRAINED", "2": b"DRAINED", "10": b"CANCELLED", "11": b"CANCELLED",
    "12": b"REJECTED", "13": b"REJECTED", "14": b"WORKER_EXIT",
    "15": b"PROCESS_EXIT", "16": b"PROCESS_EXIT", "17": b"REJECTED",
}


def require(ok):
    if not ok:
        raise ValueError("invalid isolated RT endpoint observation")


def reduce_returns(data, case):
    """Independent readback process: derive counts from dispatch-return order."""
    rows = data.split(b"\n")
    require(4 <= len(rows) <= 19 and rows[-2:] == [b"READ", b""])
    header = rows[0]
    prefix = SCOPE + case + b" "
    require(header.startswith(prefix))
    tid = header[len(prefix):]
    require(re.fullmatch(rb"[1-9][0-9]{0,9}", tid) and int(tid) < 2**32)
    events = buffers = cut = 0
    for row in rows[1:-2]:
        require(row[:1] in (b"M", b"O", b"B") and row[1:] == b" " + tid)
        if row[:1] == b"B":
            buffers += 1
            cut = events
        else:
            events += 1
    require(buffers and events and cut == events)
    return header + b" %d %d %d 0" % (events, buffers, cut)


def readback():
    case, digest = sys.stdin.buffer.readline(80).rstrip(b"\n").split()
    require(re.fullmatch(rb"(?:[1-8]|16)", case))
    with open(LOG, "rb") as f:
        data = f.read(2049)
    require(len(data) <= 2048 and sha256(data).hexdigest().encode() == digest)
    return reduce_returns(data, case)


def status_readback():
    # A fresh process reopens only the fixed local scratch file. Verify the
    # same owner process, attempt and worker plus complete transition order.
    digest, result, identity = sys.stdin.buffer.readline(256).rstrip(b"\n").split(b" ", 2)
    pid, header = identity.split(b" ", 1)
    require(re.fullmatch(rb"[1-9][0-9]{0,9}", pid) and int(pid) < 2**32)
    require(header.startswith(SCOPE))
    key, tid = header[len(SCOPE):].split(b" ")
    require(re.fullmatch(rb"[1-9]|1[0-7]", key))
    require(re.fullmatch(rb"[1-9][0-9]{0,9}", tid) and int(tid) < 2**32)
    with open(STATUS, "rb") as source:
        data = source.read(1025)
    require(len(data) <= 1024 and sha256(data).hexdigest().encode() == digest)
    rows = data.split(b"\n")
    require(rows[0] == identity and rows[-1] == b"")
    stages = rows[1:-1]
    start = [b"READY"]
    live = start + [b"RELEASE", b"RELEASED"]
    healthy = live + [b"HEALTH", b"HEALTHY"]
    draining = healthy + [b"DRAIN"]
    if stages in [p + [b"CANCEL", b"CANCELLED", b"EXIT 0"] for p in (start, live, healthy)]:
        return b"CANCELLED"
    rejected = [b"REJECTED", b"EXIT 0"]
    if stages in (start + [b"STALE_RELEASE"] + rejected,
                  live + [b"RELEASE"] + rejected,
                  healthy + [b"STALE_DRAIN"] + rejected):
        return b"REJECTED"
    if stages == live + [b"HEALTH", b"WORKER_EXIT", b"EXIT 0"]:
        return b"WORKER_EXIT"
    if stages == draining + [b"EXIT 0"]:
        return b"PROCESS_EXIT"
    if stages == draining + [b"HELD", b"EXIT 0"]:
        return b"HELD"
    require(re.fullmatch(rb"[0-9a-f]{64}", result))
    final = draining + [b"FRAME " + result, b"DRAINED"]
    if stages == final + [b"EXIT 27"]:
        return b"PROCESS_EXIT"
    if stages == final + [b"EXIT 0"]:
        return b"DRAINED"
    raise ValueError("incomplete fixture status")


def reopen(root, action, key):
    return sp.run([sys.executable, "-B", "-I", "-S", str(Path(__file__).resolve()), action],
                  cwd=root, input=key+b"\n", capture_output=True, check=True, timeout=10).stdout


def exchange(exe, case, root):
    # Only private fixed fixture subprocesses, not a service or a live listener.
    with sp.Popen([exe, case], cwd=root, stdin=sp.PIPE, stdout=sp.PIPE) as proc:
        timer = Timer(30, proc.kill)
        timer.start()
        try:
            def line(allow_eof=False):
                raw = proc.stdout.readline(512)
                if allow_eof and not raw:
                    return None
                require(raw.endswith(b"\n"))
                return raw.removesuffix(b"\n").removesuffix(b"\r")

            key = case.encode()
            ready = line()
            header = ready.removeprefix(b"READY ")
            require(ready == b"READY "+header and header.startswith(SCOPE + key + b" "))
            tid = header[len(SCOPE + key + b" "):]
            require(re.fullmatch(rb"[1-9][0-9]{0,9}", tid) and int(tid) < 2**32)
            identity = str(proc.pid).encode() + b" " + header
            status = root / STATUS
            digest = sha256()
            with status.open("xb") as journal:
                def mark(value):
                    record = value + b"\n"
                    require(journal.write(record) == len(record))
                    digest.update(record)
                    journal.flush()
                    os.fsync(journal.fileno())

                def send(verb, wrong=False):
                    mark(b"STALE_" + verb if wrong else verb)
                    scope = SCOPE + b"1 " + tid if wrong else header
                    proc.stdin.write(verb + b" " + scope + b"\n")
                    proc.stdin.flush()

                def expect(verb):
                    require(line() == verb + b" " + header)
                    mark(verb)

                mark(identity)
                mark(b"READY")
                frame = None
                result = b"-"
                if case == "10":
                    send(b"CANCEL")
                    expect(b"CANCELLED")
                elif case == "12":
                    send(b"RELEASE", wrong=True)
                    expect(b"REJECTED")
                else:
                    send(b"RELEASE")
                    expect(b"RELEASED")
                    prefix = [line() for _ in range(3)]
                    require(prefix == [bytes([k])+b" "+tid for k in b"MOB"])
                    if case == "13":
                        send(b"RELEASE")
                        expect(b"REJECTED")
                    else:
                        send(b"HEALTH")
                        if case == "14":
                            expect(b"WORKER_EXIT")
                        else:
                            expect(b"HEALTHY")
                            if case == "11":
                                send(b"CANCEL")
                                expect(b"CANCELLED")
                            elif case == "17":
                                send(b"DRAIN", wrong=True)
                                expect(b"REJECTED")
                            else:
                                send(b"DRAIN")
                                if case == "15":
                                    require(line(allow_eof=True) is None)
                                else:
                                    frame = tail(proc, root, case, line, header, tid, prefix)
                                    if frame != b"HOLD":
                                        result = sha256(frame).hexdigest().encode()
                                        mark(b"FRAME " + result)
                                    expect(b"HELD" if frame == b"HOLD" else b"DRAINED")
                proc.stdin.close()
                code = proc.wait(timeout=5)
                require(proc.stdout.read(1) == b"")
                mark(b"EXIT " + str(code).encode())
            request = b" ".join((digest.hexdigest().encode(), result, identity))
            verdict = reopen(root, "--status", request)
            require(verdict == EXPECTED.get(case, b"HELD"))
            if case == "1":
                require(reopen(root, "--status", request.replace(result, b"0"*64)) == b"HOLD")
            if case == "10":
                require(reopen(root, "--status", request+b" stale") == b"HOLD")
                with status.open("ab") as f:
                    f.write(b"extra\n")
                require(reopen(root, "--status", request) == b"HOLD")
            # Do not release a candidate on missing status or even a late
            # nonzero exit following a valid frame and DRAINED acknowledgement.
            return frame if verdict == b"DRAINED" else b"HOLD"
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()


def tail(proc, root, case, line, header, tid, prefix):
    key = case.encode()
    log = root / LOG
    digest = sha256()
    with log.open("xb") as f:
        def append(row):
            record = row + b"\n"
            require(f.write(record) == len(record))
            digest.update(record)

        append(header)
        for row in prefix:
            append(row)
        for kind in {"2": b"OB", "9": b"O"}.get(case, b""):
            row = line()
            require(row == bytes([kind]) + b" " + tid)
            append(row)
        if case != "9":
            require(line() == b"READ")
            append(b"READ")
        f.flush()
        os.fsync(f.fileno())
    if case != "9":
        if case == "3":
            with log.open("ab") as f:
                f.write(b"extra\n")
        elif case == "4":
            log.unlink()
        reply = reopen(root, "--read", key+b" "+digest.hexdigest().encode())
        if case in ("3", "4"):
            require(reply == b"HOLD")
        else:
            require(reply.startswith(header + b" "))
            parts = reply.split()
            for mode, index, replacement in (("5", 2, b"1"), ("6", 3, b"0"),
                                             ("7", -2, b"1"), ("8", -1, b"1")):
                if mode == case:
                    parts[index] = replacement
            reply = b" ".join(parts)
        proc.stdin.write(reply + b"\n")
        proc.stdin.flush()
    return line()


def run():
    exe = Path.cwd() / "frame.exe"
    require(sys.platform == "win32" and exe.is_file())
    for case in map(str, range(1, 18)):
        with tempfile.TemporaryDirectory(dir=exe.parent) as tmp:
            frame = exchange(exe, case, Path(tmp))
        if case == "1":
            first = frame
        elif case == "2":
            sealed = dict(json.loads(first), otherEvents="2", bufferCallbacks="2")
            require(frame == json.dumps(sealed, separators=(",", ":")).encode("ascii"))
        else:
            require(frame == b"HOLD")
    return first


if __name__ == "__main__":
    if sys.argv[1:] in (["--read"], ["--status"]):
        try:
            result = readback() if sys.argv[1] == "--read" else status_readback()
        except (ValueError, OSError):
            result = b"HOLD"
    else:
        require(not sys.argv[1:])
        result = run()
    sys.stdout.buffer.write(result)
