"""Single-owner supervisor for the isolated FILE comparison candidate.

This build has one fixed *synthetic* worker. Framing and fresh challenges
correlate a child response; they do not authenticate a protected principal.
No service registration, detached PID control, trust or production mode.
"""
from contextlib import contextmanager
import json
import os
from pathlib import Path
from queue import Queue
from secrets import token_hex
import subprocess
import sys
import tempfile
from threading import Lock, Thread

from file_terminal_r1 import FileAssembly, FileEnrollment, Hold, pin
from file_role_identity import observe

_WORKER = Path(__file__).resolve().with_name("test_file_custody_readback.py")
_LIMIT = 4096


def _wire(value):
    data = json.dumps(value, separators=(",", ":"), allow_nan=False).encode("ascii") + b"\n"
    if len(data) > _LIMIT:
        raise Hold("FILE_ROLE_FRAME_LIMIT")
    return data


def _parse(raw):
    value = json.loads(raw)
    if type(value) is not list or _wire(value) != raw:
        raise Hold("FILE_ROLE_BAD_FRAME")
    return value


def serve_fixture(check_health, compare):
    """Child loop; only callbacks compiled into the synthetic worker are used."""
    for allowed in (("start",), ("health", "stop"), ("compare", "stop"), ("stop",)):
        token, op, payload = _parse(sys.stdin.buffer.readline(_LIMIT + 1))
        if (type(token) is not str or len(token) != 32 or bytes.fromhex(token).hex() != token
                or op not in allowed or (op != "compare" and payload is not None)):
            raise Hold("FILE_ROLE_PROTOCOL")
        result = True
        if op == "health":
            result = check_health(bytes.fromhex(token))
        elif op == "compare":
            result = compare(payload)
        sys.stdout.buffer.write(_wire([os.getpid(), token, op, result]))
        sys.stdout.buffer.flush()
        if op == "stop":
            return


def _receive(stream, mailbox):
    # A fixed four-exchange protocol plus EOF. Never accumulate unbounded
    # output, including on a bad or stalled child.
    try:
        for _ in range(5):
            row = stream.readline(_LIMIT + 1)
            mailbox.put(row)
            if not row or len(row) > _LIMIT:
                return
    except Exception:
        mailbox.put(None)


class FileSupervisor:
    """One comparison at most; stop/reap before exposing any evidence."""

    def __init__(self, assembly):
        if (type(assembly) is not FileAssembly or type(assembly.enrollment) is not FileEnrollment
                or not all(map(pin, (assembly.returned_pin, assembly.original_binding, assembly.bundle)))):
            raise Hold("FILE_ROLE_ASSEMBLY")
        e = assembly.enrollment
        e.check()
        self._assembly = assembly
        self._labels = [e.broker, e.begin, e.end, e.volume, *(v.hex() for v in
            (e.attempt, e.generation, e.lease, e.run, e.context, e.session, e.file_id,
             assembly.returned_pin, assembly.original_binding, assembly.bundle))]
        self._lock = Lock()
        self._phase = "NEW"
        self._process = self._reader = self._home = None
        self._mailbox = Queue()
        self._verified_signatures = 0
        self._observed = None
        self._compare_requests = 0
        self._checks = 0

    def status(self):
        with self._lock:
            p = self._process
            code = p.poll() if p is not None else None
            if self._phase in ("STARTED", "READY") and code is not None:
                self._abort()
            return {"state":self._phase, "pid":p.pid if p else None, "returncode":code,
                    "verified_signatures":self._verified_signatures,
                    "identity_checks":self._checks, "compare_requests":self._compare_requests,
                    "identity_backend":self._observed.backend if self._observed else None,
                    "same_principal":self._observed.same_principal if self._observed else None,
                    "alive":p is not None and code is None, "reaped":code is not None}

    def _check_worker(self):
        pair = observe(self._process)
        self._checks += 1
        if self._observed is not None and pair != self._observed:
            raise Hold("FILE_ROLE_ASSOCIATION_CHANGED")
        self._observed = pair
        if type(self) is not SyntheticFileSupervisor:
            pair.require_independent()
        elif not pair.same_principal:
            raise Hold("FILE_ROLE_FIXTURE_IDENTITY_CHANGED")

    def _ask(self, op, payload=None):
        self._check_worker()
        if op == "compare":
            self._compare_requests += 1
        p = self._process
        token = token_hex(16)
        data = _wire([token, op, payload])
        # One bounded request in an otherwise empty pipe; no pipelining.
        if p.poll() is not None or len(data) > 2048 or p.stdin.write(data) != len(data):
            raise Hold("FILE_ROLE_NOT_RUNNING")
        p.stdin.flush()
        row = _parse(self._mailbox.get(timeout=40 if op == "compare" else 10))
        if len(row) != 4 or type(row[0]) is not int or row[:3] != [p.pid, token, op]:
            raise Hold("FILE_ROLE_RESPONSE_MISMATCH")
        return row[3]

    def _shutdown(self, clean):
        p = self._process
        if p is not None:
            try:
                try:
                    p.stdin.close()
                except OSError:
                    clean = False
                try:
                    p.wait(timeout=5 if clean else 1)
                except subprocess.TimeoutExpired:
                    clean = False
                    p.kill()  # only the exact child we own, never a supplied PID
                    p.wait(timeout=5)
            finally:
                if self._reader is not None and self._reader.ident is not None:
                    self._reader.join(timeout=5)
                    if self._reader.is_alive():
                        raise Hold("FILE_ROLE_READER_UNCONFIRMED")
                p.stdout.close()
        if self._home is not None:
            self._home.cleanup()
        if clean and p.returncode == 0 and self._mailbox.get_nowait() == b"":
            self._phase = "STOPPED"
        else:
            self._phase = "HELD"

    def _abort(self):
        if self._phase in ("STOPPED", "HELD", "CLEANUP_UNKNOWN"):
            return
        self._phase = "CLEANUP_UNKNOWN"
        self._shutdown(False)

    @contextmanager
    def _step(self, *expected):
        with self._lock:
            if self._phase not in expected:
                raise Hold("FILE_ROLE_WRONG_STATE")
            try:
                yield
            except BaseException as error:
                self._abort()
                if isinstance(error, Exception) and not isinstance(error, Hold):
                    raise Hold("FILE_ROLE_UNKNOWN_NO_RETRY") from error
                raise

    def start(self):
        with self._step("NEW"):
            self._home = tempfile.TemporaryDirectory(prefix="df-file-role-")
            env = {k:v for k,v in os.environ.items()
                   if k.upper() in {"SYSTEMROOT","WINDIR","PATH","PATHEXT","COMSPEC"}}
            env.update(TEMP=self._home.name, TMP=self._home.name, TMPDIR=self._home.name)
            self._process = subprocess.Popen(
                [sys.executable,"-B","-I","-S",str(_WORKER),"--synthetic-worker"],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                cwd=self._home.name, close_fds=True, env=env)
            self._reader = Thread(target=_receive, args=(self._process.stdout, self._mailbox), daemon=True)
            self._reader.start()
            if self._ask("start") is not True:
                raise Hold("FILE_ROLE_START")
            self._phase = "STARTED"

    def health(self):
        with self._step("STARTED"):
            if self._ask("health") is not True:
                raise Hold("FILE_ROLE_HEALTH")
            self._phase = "READY"
            return True

    def _stop(self):
        if self._ask("stop") is not True:
            raise Hold("FILE_ROLE_STOP_UNCONFIRMED")
        self._phase = "CLEANUP_UNKNOWN"
        self._shutdown(True)
        if self._phase != "STOPPED":
            raise Hold("FILE_ROLE_EXIT_UNCONFIRMED")

    def stop(self):
        with self._step("STARTED", "READY"):
            self._stop()

    def compare_once(self):
        with self._step("READY"):
            row = self._ask("compare", self._labels)
            if (type(row) is not list or len(row) != 2 or type(row[0]) is not int or row[0] != 12
                    or type(row[1]) is not dict):
                raise Hold("FILE_ROLE_INCOMPLETE")
            evidence = row[1]
            t = bytes.fromhex(evidence["terminal_proof"])
            r = bytes.fromhex(evidence["protected_original_readback"])
            if t == r or self._assembly.for_r1(t, r) != evidence:
                raise Hold("FILE_ROLE_ASSEMBLY_MISMATCH")
            self._stop()
            self._verified_signatures = row[0]
            return evidence

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *_):
        with self._lock:
            self._abort()


class SyntheticFileSupervisor(FileSupervisor):
    """Fixture only: require the SAME principal; never protected or independent."""

    def __init__(self, assembly, *, expected_owner=None):
        super().__init__(assembly)
        self._expected_owner = expected_owner

    def _check_worker(self):
        super()._check_worker()
        if self._expected_owner is not None and (
                self._observed.backend != "win32_token_user"
                or self._observed.owner != self._expected_owner
                or self._observed.worker.instance[2] != self._expected_owner.instance[2]):
            raise Hold("FILE_ROLE_SERVICE_OWNER_CHANGED")
