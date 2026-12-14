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
    require(re.fullmatch(rb"[1-8]", case))
    with open(LOG, "rb") as f:
        data = f.read(2049)
    require(len(data) <= 2048 and sha256(data).hexdigest().encode() == digest)
    return reduce_returns(data, case)


def exchange(exe, case, root):
    # Cases are fixed by this driver. No result from one attempt can be used
    # to advance another. Bound the child even during blocking pipe reads.
    with sp.Popen([exe, case], cwd=root, stdin=sp.PIPE, stdout=sp.PIPE) as proc:
        timer = Timer(20, proc.kill)
        timer.start()
        try:
            def line():
                raw = proc.stdout.readline(512)
                require(raw.endswith(b"\n"))
                return raw.removesuffix(b"\n").removesuffix(b"\r")

            expected = {"2": b"MOBOB", "9": b"MOBO"}.get(case, b"MOB")
            header = line()
            key = case.encode()
            require(header.startswith(SCOPE + key + b" "))
            tid = header.split()[-1]
            log = root / LOG
            digest = sha256()
            with log.open("xb") as f:
                def append(row):
                    record = row + b"\n"
                    require(f.write(record) == len(record))
                    digest.update(record)

                append(header)
                for kind in expected:
                    row = line()
                    require(row == bytes([kind]) + b" " + tid)
                    append(row)
                if case != "9":
                    require(line() == b"READ")
                    append(b"READ")
                f.flush()
                os.fsync(f.fileno())
            if case != "9":
                if case == "3":  # committed bytes changed before reopen
                    with log.open("ab") as f:
                        f.write(b"extra\n")
                elif case == "4":  # no original
                    log.unlink()
                read = sp.run([sys.executable, "-B", "-I", "-S", str(Path(__file__).resolve()), "--read"],
                              cwd=root, input=key+b" "+digest.hexdigest().encode()+b"\n",
                              capture_output=True, check=True, timeout=10)
                reply = read.stdout
                if case in ("3", "4"):
                    require(reply == b"HOLD")
                else:
                    require(reply.startswith(header + b" "))
                    parts = reply.split()
                    if case == "5":
                        parts[2] = b"1"  # wrong attempt
                    if case == "6":
                        parts[3] = b"0"  # wrong worker
                    if case == "7":
                        parts[-2] = b"1"  # conflicting cut
                    if case == "8":
                        parts[-1] = b"1"  # queue drop
                    reply = b" ".join(parts)
                proc.stdin.write(reply + b"\n")
                proc.stdin.flush()
            proc.stdin.close()
            frame = line()
            require(proc.wait(timeout=5) == 0 and proc.stdout.read(1) == b"")
            return frame
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()


def run():
    exe = Path.cwd() / "frame.exe"
    require(sys.platform == "win32" and exe.is_file())
    for case in "123456789":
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
    if sys.argv[1:] == ["--read"]:
        try:
            result = readback()
        except (ValueError, OSError):
            result = b"HOLD"
    else:
        require(not sys.argv[1:])
        result = run()
    sys.stdout.buffer.write(result)
