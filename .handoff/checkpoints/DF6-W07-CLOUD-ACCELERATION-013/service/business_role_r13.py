"""Resident R13 fixture role. Fixed ordinary input only, never retry an intent.

One process keeps supervising successive R12 child workloads. A cycle is
admissible only after native coordination of both prior results. Each workload
gets fresh scratch, no terminal record on uncertainty, no real ETW or writer.
"""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
spec = spec_from_file_location("business_role_r12", ROOT / "business_role_r12.py")
old = module_from_spec(spec)
spec.loader.exec_module(old)
need = old.need


def message(kind, role, nonce, cycle):
    return f"W07-R13 {kind} {role} {nonce} {cycle}\n".encode("ascii")


def match(path, expected):
    need(old.exact(path) and path.stat().st_size == len(expected))
    with path.open("rb") as f:
        need(f.read(len(expected) + 1) == expected)


def publish(path, data):
    # Windows rename does not replace an existing target. The extra test also
    # rejects dangling links, stale completed work and duplicate terminal writes.
    need(not os.path.lexists(path))
    old.publish(path, data)
    match(path, data)


def encoded(row):
    return json.dumps(row, sort_keys=True, allow_nan=False).encode("ascii")


def serve(role, nonce, mode, expected, scope, where):
    need(where.resolve(strict=True) == where and where.is_dir())
    stop = where / (role + ".stop")
    trip = where / (role + ".trip")
    ready = where / (role + ".ready")
    closed = where / (role + ".closed")
    # This process must never inherit another attempt, even after a clean
    # shutdown. The native parent also guards the whole nonce on restart.
    need(not any(p.name.lower().startswith(role + ".") for p in where.iterdir()))
    cycle = 1
    idle = time.monotonic() + 70
    stalled = False
    while time.monotonic() < idle:
        if os.path.lexists(stop):
            match(stop, old.wire("STOP", role, nonce))
            publish(closed, old.wire("CLOSED", role, nonce))
            return
        if os.path.lexists(trip):
            need(mode == "early-exit" and role == "file" and cycle > 3)
            match(trip, old.wire("TRIP", role, nonce))
            raise SystemExit(26)
        prefix = role if cycle == 1 else f"{role}.{cycle}"
        go = where / (prefix + ".go")
        if stalled or (cycle > 1 and not os.path.lexists(go)):
            time.sleep(.04)
            continue
        if cycle > 1:
            match(ready, old.wire("READY", role, nonce))
            match(last_result, last_bytes)
            match(last_marker, last_signal)
            match(where / f"both.{cycle-1}.healthy", message("HEALTH", "both", nonce, cycle-1))
            match(go, message("GO", role, nonce, cycle))
        intent = where / (prefix + ".intent")
        result = where / (prefix + ".result")
        marker = ready if cycle == 1 else where / (prefix + ".done")
        work = where / f"{role}.{cycle}.work"
        for path in (intent, result, marker, work):
            need(not os.path.lexists(path) and not os.path.lexists(str(path) + ".new"))
        if os.path.lexists(stop):
            continue
        claimed = message("INTENT", role, nonce, cycle)
        publish(intent, claimed)
        # Explicit fault injection: retain the unanswered intent. Do not
        # fabricate a timeout receipt, a completed dispatch or a new attempt.
        if mode == "timeout" and role == "rt" and cycle == 2:
            stalled = True
            continue
        work.mkdir()
        started = time.monotonic_ns()
        try:
            need(work.resolve(strict=True) == work)
            if os.path.lexists(stop):
                continue
            row = old.run(role, nonce, mode, expected, scope, work)
        finally:
            # Never recursively delete unexpected files; residue fails closed.
            work.rmdir()
        elapsed = time.monotonic_ns() - started
        need(elapsed > 0 and not os.path.lexists(work))
        match(intent, claimed)
        if cycle > 1:
            match(go, message("GO", role, nonce, cycle))
            match(where / f"both.{cycle-1}.healthy", message("HEALTH", "both", nonce, cycle-1))
        raw = encoded(dict(row, cycle=cycle, role=role, nonce=nonce,
                           worker_pid=os.getpid(), work_ns=elapsed, scratch_released=True,
                           proof_sha256=sha256(encoded(row)).hexdigest()))
        signal = (old.wire("READY", role, nonce) if cycle == 1
                  else message("DONE", role, nonce, cycle))
        publish(result, raw)
        publish(marker, signal)
        last_result, last_bytes = result, raw
        last_marker, last_signal = marker, signal
        cycle += 1
        idle = time.monotonic() + 70
    raise SystemExit(4)


def main():
    role, nonce, mode, expected, scope = sys.argv[1:]
    need(sys.platform == "win32" and sys.flags.isolated and sys.flags.no_site
         and sys.flags.dont_write_bytecode and role in ("file", "rt")
         and re.fullmatch("[a-f0-9]{32}", nonce) and re.fullmatch("[a-f0-9]{64}", expected)
         and mode in ("healthy", "partial", "early-exit", "timeout", "disconnect")
         and scope in ("foreground", "service"))
    serve(role, nonce, mode, expected, scope, ROOT / "scratch" / nonce)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        old.failure("fixture_subprocess", e.returncode,
                    sha256((e.stderr or b"") + (e.stdout or b"")).hexdigest())
        raise SystemExit(3)
    except Exception as e:
        old.failure(type(e).__name__)
        raise SystemExit(3)
