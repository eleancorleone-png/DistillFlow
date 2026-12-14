"""Read-only OS principal observations for a supervisor and its own worker.

Only direct Popen children. No worker-supplied PID, SID, token or handle.
An observation is neither enrollment nor proof of continuous isolation.
"""
import os
from contextlib import ExitStack
from dataclasses import dataclass
from hashlib import sha256
from functools import lru_cache
from types import ModuleType
from pathlib import Path
import subprocess
import sys

from file_workflow_r1 import Hold


@dataclass(frozen=True, repr=False)
class _Principal:
    subject: bytes
    instance: tuple


@dataclass(frozen=True, repr=False)
class WorkerPair:
    backend: str
    owner: _Principal
    worker: _Principal

    @property
    def same_principal(self):
        # Distinct tokens, logons or process IDs cannot turn the same SID
        # into two independent principals.
        return self.owner.subject == self.worker.subject

    def require_independent(self):
        if self.same_principal:
            raise Hold("FILE_ROLE_SAME_PRINCIPAL")
        # No trusted role enrollment exists in this installation. Do not
        # let a different SID alone commission the synthetic worker.
        raise Hold("FILE_ROLE_ENROLLMENT_UNCONFIGURED")


def _win_measure(api, handle, pid, query):
    first = api.process(handle)
    if not first or first[0] != pid or first[1] <= 0:
        raise Hold("FILE_ROLE_PROCESS_UNKNOWN")
    with ExitStack() as stack:
        token = api.open(handle, query)
        stack.callback(api.close, token)
        sample = api.sample(token)
        again = api.open(handle, query)
        if again == token:
            raise Hold("FILE_ROLE_TOKEN_ALIAS")
        stack.callback(api.close, again)
        if (sample[0][0] != 1 or not api.same(token, again) or sample != api.sample(again)
                or api.process(handle) != first):
            raise Hold("FILE_ROLE_PRIMARY_CHANGED")
        key, user, session, elevated, integrity = sample
        return _Principal(sha256(user).digest(), (first, key, session, elevated, integrity))


@lru_cache(maxsize=1)
def _probe():
    # Import the exact historical module without selecting from sys.path
    # or changing the interpreter's process-wide search order.
    root = Path(__file__).resolve().parents[2] / ".handoff" / "model-tools"
    path = root / "q04-nc05-held-primary-probe-r1" / "q04_held_primary_probe.py"
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != "95d033965afd3fddfd5ac0d9c49c57a0e8b9c4da7f747cd8b9569e6da8c01b10":
        raise Hold("FILE_ROLE_DEPENDENCY_UNKNOWN")
    module = ModuleType("file_held_primary_probe")
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def _windows(child):
    # Reuse NC05's bounded SID/TokenStatistics reader, not its unrelated
    # lane-specific elevation, session and medium-integrity admission policy.
    primary = _probe()
    api = primary._Windows()
    # GetCurrentProcess pseudo handle; the child's CPython process handle
    # remains owned by Popen. Neither is closed or reopened by PID here.
    own = _win_measure(api, primary.H(-1).value, os.getpid(), primary.TOKEN_QUERY)
    other = _win_measure(api, int(child._handle), child.pid, primary.TOKEN_QUERY)
    return WorkerPair("win32_token_user", own, other)


def _linux(pid):
    # Linux CI analogue only; inspect the four UID fields of this process
    # or our own unreaped child. Popen.poll brackets each sample.
    with open(f"/proc/{pid}/status", "rb") as status:
        for row in status:
            if row.startswith(b"Uid:"):
                ids = tuple(map(int, row.split()[1:]))
                if len(ids) != 4 or len(set(ids)) != 1:
                    break
                return _Principal(sha256(ids[0].to_bytes(4, "big")).digest(), (pid,))
    raise Hold("FILE_ROLE_UID_UNKNOWN")


def observe(child):
    if (type(child) is not subprocess.Popen or child.poll() is not None
            or child.pid == os.getpid()):
        raise Hold("FILE_ROLE_PROCESS_UNKNOWN")
    try:
        if sys.platform == "win32":
            pair = _windows(child)
        elif sys.platform == "linux":
            pair = WorkerPair("linux_uid", _linux(os.getpid()), _linux(child.pid))
        else:
            raise Hold("FILE_ROLE_OS_UNSUPPORTED")
        if child.poll() is not None:
            raise Hold("FILE_ROLE_PROCESS_UNKNOWN")
        return pair
    except Hold:
        raise
    except Exception:
        raise Hold("FILE_ROLE_OBSERVATION_UNKNOWN") from None
