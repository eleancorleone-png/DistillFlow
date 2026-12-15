"""Trusted Windows operator API for the isolated FILE Personal store."""
from contextlib import contextmanager
from dataclasses import dataclass
from enum import Enum
import hashlib
import json
import os
import re
import secrets
import sqlite3
import threading
from types import SimpleNamespace
import uuid
from weakref import WeakSet


class FilePersonalError(Exception):
    """A failed call never implies that it is safe to repeat source I/O."""
    measurement_qualified = False
    coverage = "UNKNOWN"
    LogBuffersLost = None

    def __init__(self, reason, status="REJECTED"):
        self.status, self.reason = status, reason
        super().__init__(f"{status}: {reason}")


class FileMode(Enum):
    CURRENT = "operator confirms continuously current installation"
    RECOVERY = "inspect and read only"


def _engine():
    if os.name != "nt":
        raise FilePersonalError("WINDOWS_REQUIRED")
    from . import _file_personal_r30
    return _file_personal_r30


@contextmanager
def _boundary():
    engine = _engine()
    try:
        yield engine
    except engine.Refusal as exc:
        raise FilePersonalError(exc.reason, exc.status) from exc
    except sqlite3.Error as exc:
        raise FilePersonalError(getattr(exc, "sqlite_errorname", "SQLITE"), "HOLD") from exc
    except OSError as exc:
        raise FilePersonalError("OS_ERROR", "HOLD") from exc


def _absolute(name):
    # Lexical only. Preserve the approved spelling for R30's own path checks.
    path = os.fspath(name)
    if type(path) is not str or not re.match(r"^[A-Za-z]:[\\/]", path):
        raise FilePersonalError("ABSOLUTE_LOCAL_PATH_REQUIRED")
    return path


def _project(principal_id, project_id, salt):
    if not all(type(v) is str and v.strip() for v in (principal_id, project_id, salt)):
        raise FilePersonalError("INVALID_SCOPE")
    # Reject malformed Unicode without normalizing valid identifiers.
    try:
        for value in (principal_id, project_id, salt):
            value.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise FilePersonalError("INVALID_SCOPE") from exc
    # A random per-installation namespace in R30's p30 UUID format. Changing
    # either SDK identifier also changes the project checked by R30's audit.
    scope = json.dumps(["FILE/31", principal_id, project_id, salt], ensure_ascii=True)
    raw = hashlib.sha256(scope.encode("ascii")).digest()
    return "p30:" + str(uuid.UUID(bytes=raw[:16], version=4))


@dataclass(frozen=True)
class FileInstallation:
    """Retain all fields independently of the DB. No store discovery on reopen."""
    database: str
    principal_id: str
    project_id: str
    salt: str
    store: str

    @property
    def project(self):
        return _project(self.principal_id, self.project_id, self.salt)


@dataclass(frozen=True, eq=False)
class FileApproval:
    """One live operator decision. Only the issuing handle can consume it."""
    installation: FileInstallation
    task: str
    source: str
    sha256: str
    length: int


class FilePersonal:
    """One local operator and project. No fixture grants or source retries."""

    @classmethod
    def initialize(cls, database, *, principal_id, project_id):
        """Create a new store exclusively. Never replace or adopt an existing DB."""
        salt = secrets.token_hex(32)
        project = _project(principal_id, project_id, salt)
        with _boundary() as engine:
            path = _absolute(database)
            reply, _ = engine.execute(SimpleNamespace(command="init", db=path, project=project))
        pin = FileInstallation(path, principal_id, project_id, salt, reply["store"])
        return cls(pin, principal_id=principal_id, project_id=project_id, mode=FileMode.CURRENT)

    def __init__(self, installation, *, principal_id, project_id, mode: FileMode):
        """Reopen with independently retained pins and explicit continuity decision."""
        if (type(installation) is not FileInstallation or type(mode) is not FileMode
                or type(principal_id) is not str or type(project_id) is not str
                or (principal_id, project_id) != (installation.principal_id, installation.project_id)
                or type(installation.database) is not str or type(installation.store) is not str
                or not re.fullmatch(r"p30s:[0-9a-f]{64}:[0-9a-f]{64}", installation.store)):
            raise FilePersonalError("INSTALLATION_BINDING")
        with _boundary() as engine:
            path = _absolute(installation.database)
            project = installation.project
            with engine.database(path, project, installation.store) as (db, store):
                engine.audit(db, project, store)
        self._pin = installation
        self._mode = mode
        self._pending = WeakSet()
        self._lock = threading.Lock()

    @property
    def installation(self):
        return self._pin

    def _require_current(self):
        if self._mode is not FileMode.CURRENT:
            raise FilePersonalError("RECOVERY_READ_ONLY")

    def approve_new(self, source, *, sha256: str, length: int) -> FileApproval:
        """Operator approves one new task. Record its ID before calling deliver."""
        self._require_current()
        if (type(sha256) is not str or not re.fullmatch(r"[0-9a-f]{64}", sha256)
                or type(length) is not int or not 0 <= length <= _engine().LIMIT):
            raise FilePersonalError("EXPECTED_BINDING")
        approval = FileApproval(self._pin, "p30:" + str(uuid.uuid4()),
                                _absolute(source), sha256, length)
        with self._lock:
            self._pending.add(approval)
        return approval

    def _execute(self, command, task, **fields):
        pin = self._pin
        with _boundary() as engine:
            return engine.execute(SimpleNamespace(command=command, db=pin.database,
                                  project=pin.project, store=pin.store, task=task, **fields))

    def deliver(self, approval: FileApproval) -> dict:
        """Spend a live approval before admission, even on contention or lost reply."""
        self._require_current()
        with self._lock:
            if type(approval) is not FileApproval or approval not in self._pending:
                raise FilePersonalError("NO_LIVE_APPROVAL")
            self._pending.remove(approval)
        binding = dict(sha=approval.sha256, size=str(approval.length))
        admitted, _ = self._execute("admit", approval.task, **binding)
        if admitted["status"] != "NEW":
            raise FilePersonalError("ADMISSION_UNCERTAIN", "HOLD")
        result, _ = self._execute("deliver", approval.task, source=approval.source, **binding)
        if result["status"] != "DELIVERED":
            raise FilePersonalError("DELIVERY_UNCERTAIN", "HOLD")
        return result

    def reconcile(self, task: str) -> dict:
        """Inspect a known task, including UNKNOWN, NEW and reserved HOLD. Never admit."""
        return self._execute("inspect", task)[0]

    def read(self, delivery: dict) -> bytes:
        """Require the exact audited delivery and verify all retrieved bytes."""
        if type(delivery) is not dict or delivery.get("status") != "DELIVERED":
            raise FilePersonalError("DELIVERY_REQUIRED")
        current, data = self._execute("retrieve", delivery.get("task"))
        if (current["status"] != "DELIVERED" or type(data) is not bytes
                or _engine().canonical(current) != _engine().canonical(delivery)
                or len(data) != current["expected_bytes"]
                or hashlib.sha256(data).hexdigest() != current["expected_sha256"]):
            raise FilePersonalError("RECEIPT_OR_CONTENT_MISMATCH", "HOLD")
        return data
