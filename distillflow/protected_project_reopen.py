"""098 one-project synthetic W02 prototype; no installed entry or production authority.

Only a trusted hosted Windows coordinator may instantiate this broker. It proves
the broker/candidate OS tokens and the broker-only ACL before supplying peers.
Neither a request body nor an on-disk project can authenticate a caller.
"""
from contextlib import contextmanager
from dataclasses import dataclass
import json
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import stat
from subprocess import CompletedProcess
import tempfile
from threading import RLock
from time import monotonic

from .contracts import Command
from .state import SCHEMA, FixtureAuthority, Session, State, StateError, canonical, digest

_SID = re.compile(r"S-1-5-21(?:-[0-9]{1,10}){4}")
_CHANNEL = re.compile(r"[a-zA-Z0-9_-]{1,64}")
_TOKEN = re.compile(r"[0-9a-f]{64}")
_PROJECT = "synthetic-project"
_HEAD_LIMIT = 16 * 1024
_DB_LIMIT = 2 * 1024 * 1024
_MAX_REVISION = 2


@dataclass(frozen=True)
class VerifiedPeer:
    """Trusted channel metadata; never deserialize this from candidate JSON."""

    sid: str
    channel_id: str


def _require(ok, reason):
    if not ok:
        raise StateError(reason)


def _valid(pattern, value):
    return type(value) is str and pattern.fullmatch(value) is not None


def _identity(info):
    return info.st_dev, info.st_ino


def _not_reparse(info):
    return not getattr(info, "st_file_attributes", 0) & 0x400


def _regular(info):
    return (stat.S_ISREG(info.st_mode) and info.st_nlink == 1
            and _not_reparse(info) and info.st_ino != 0)


def _present(path):
    # Do not confuse a dangling link with an absent endpoint.
    return os.path.lexists(path)


def _read_small(path, limit):
    first = path.lstat()
    _require(_regular(first) and 0 < first.st_size <= limit, "STORE_MISMATCH")
    with path.open("rb") as source:
        before = os.fstat(source.fileno())
        _require(os.path.samestat(first, before), "STORE_MISMATCH")
        raw = source.read(limit + 1)
        after = os.fstat(source.fileno())
    last = path.lstat()
    _require(len(raw) == before.st_size == after.st_size == last.st_size
             and 0 < len(raw) <= limit and _regular(last)
             and os.path.samestat(after, last)
             and before.st_mtime_ns == after.st_mtime_ns == last.st_mtime_ns,
             "STORE_MISMATCH")
    return raw, before


def _publish(source, target, *, replace):
    if os.name == "nt":
        # Reuse fixed native binding style. Both files are in one protected
        # directory. No replace for first publication, even under rival launch.
        from ctypes import get_last_error, WinError, WinDLL, wintypes
        move = WinDLL("kernel32", use_last_error=True).MoveFileExW
        move.argtypes = wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD
        move.restype = wintypes.BOOL
        if not move(str(source), str(target), 8 | int(replace)):
            raise WinError(get_last_error())
    elif replace:
        os.replace(source, target)
    else:
        os.link(source, target)


def _hold(reason):
    return {"status": "HOLD", "reason": reason}


def _readonly_fields(path):
    # Only examine an already closed, externally pinned store. Never use
    # SQLite metadata, grants, or even an intact file as an authority source.
    with _closing_db(path) as db:
        fields = db.execute(
            "SELECT lineage,generation,schema_version,write_seq FROM instance"
        ).fetchall()
        projects = db.execute("SELECT id,revision FROM project").fetchall()
        _require(len(fields) == len(projects) == 1, "STORE_MISMATCH")
        lineage, generation, schema, sequence = fields[0]
        project, revision = projects[0]
        _require(type(schema) is int and schema == SCHEMA
                 and _valid(re.compile(r"[0-9a-f]{32}"), lineage)
                 and type(generation) is int and generation == 1
                 and type(sequence) is int and type(revision) is int
                 and 0 <= revision <= _MAX_REVISION and sequence == revision + 1,
                 "STORE_MISMATCH")
        return dict(project=project, lineage=lineage, generation=generation,
                    write_seq=sequence, revision=revision)


@contextmanager
def _closing_db(path):
    db = sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True, timeout=1)
    try:
        yield db
    finally:
        db.close()


class SyntheticProjectBroker:
    """One live coordinator and at most one leased logic writer.

    The separate protected directory, controlled confirmed selection, and
    verified peer/channel objects are prerequisites, not generated here.
    A cold instance cannot acquire authority over any existing project.
    """

    def __init__(self, root, *, broker_sid, candidate_sid, project_id=_PROJECT):
        _require(_valid(_SID, broker_sid) and _valid(_SID, candidate_sid)
                 and broker_sid != candidate_sid and project_id == _PROJECT, "SCOPE_DENIED")
        root = Path(root)
        _require(root.is_absolute() and ".." not in root.parts and root != Path(root.anchor),
                 "SCOPE_DENIED")
        # Pick only a pinned preregistered directory, never a candidate path.
        self._root = root
        info = self._directory()
        self._root_id = _identity(info)
        self._candidate_sid = candidate_sid
        self.project_id = project_id
        self.database = root / "project.sqlite3"
        self.head_path = root / "protected-head.json"
        self._lease = None
        self._tickets = {}
        self._revoked = False
        self._lock = RLock()
        self._sealed = None
        self._head = None
        self._serial = 0
        self._blocked = (_present(self.head_path) or _present(self.database)
                         or self._has_sidecars()
                         or any(root.glob(".project-head-*.tmp")))
        # No bootstrapping from DB, on either the ordinary or restricted path.
        self._authority = FixtureAuthority()
        self._session = Session(candidate_sid, project_id)

    def _directory(self):
        if os.name == "nt":
            from ._file_personal_r30 import local_path, Refusal
            try:
                _require(local_path(self._root) == self._root, "STORE_MISMATCH")
            except Refusal as exc:
                raise StateError("STORE_MISMATCH") from exc
        info = self._root.lstat()
        _require(stat.S_ISDIR(info.st_mode) and _not_reparse(info) and info.st_ino,
                 "STORE_MISMATCH")
        if os.name != "nt":
            # Logical tests only. No POSIX run attests Windows ACL or SID.
            _require(not info.st_mode & 0o077, "STORE_MISMATCH")
        return info

    def _guard_directory(self):
        _require(self._root_id == _identity(self._directory()), "STORE_MISMATCH")

    def _has_sidecars(self):
        return any(_present(Path(str(self.database) + suffix))
                   for suffix in ("-wal", "-shm", "-journal"))

    def _peer_reason(self, peer):
        if (type(peer) is not VerifiedPeer or peer.sid != self._candidate_sid
                or not _valid(_CHANNEL, peer.channel_id)):
            return "PEER_DENIED"
        return "REVOKED" if self._revoked else None

    def approve(self, peer, *, operation, project_id, selection):
        """Trusted explicit selection, independent of candidate-supplied JSON."""
        with self._lock:
            blocked = self._peer_reason(peer)
            _require(not blocked, blocked)
            _require(type(operation) is str and operation in ("create", "open")
                     and type(project_id) is str and project_id == self.project_id
                     and isinstance(selection, (str, Path))
                     and str(selection) == str(self.database), "SCOPE_DENIED")
            now = monotonic()
            self._tickets = {k: v for k, v in self._tickets.items() if v[-1] > now}
            _require(len(self._tickets) < 8, "APPROVAL_DENIED")
            ticket = secrets.token_hex(32)
            self._tickets[ticket] = (peer, operation, project_id, self._serial, now + 60)
            return ticket

    def revoke(self):
        with self._lock:
            self._revoked = True
            self._tickets.clear()
            self._authority.set_grant(self._session)

    def mark_unknown(self, peer):
        """Trusted coordinator call when its admitted request lost acknowledgement."""
        with self._lock:
            problem = self._peer_reason(peer)
            if problem:
                return _hold(problem)
            if self._lease is not None and self._lease[0] != peer:
                return _hold("LEASE_DENIED")
            if not self._blocked:
                self._blocked = True
                self._serial += 1
                try:
                    self._write_head("PENDING", "ack_lost", self._sealed)
                except (OSError, StateError):
                    # Do not clear the live fence even if trusted retention
                    # cannot be confirmed. A new broker has no old authority.
                    pass
            return _hold("UNKNOWN")

    def _current_head(self, *, creating=False):
        self._guard_directory()
        if creating:
            _require(self._head is None and not _present(self.head_path)
                     and not _present(self.database) and not self._has_sidecars(),
                     "ALREADY_EXISTS")
        else:
            _require(self._head is not None, "NOT_FOUND")
            actual, _ = _read_small(self.head_path, _HEAD_LIMIT)
            _require(actual == self._head, "STORE_MISMATCH")

    def _seal_inner(self, *, known=None, native_identity=None):
        _require(not self._has_sidecars(), "STORE_MISMATCH")
        raw, opened = _read_small(self.database, _DB_LIMIT)
        native = native_identity if native_identity is not None else list(_identity(opened))
        pin = digest(raw)
        # Compare bytes/object before opening SQLite even read-only. Valid old
        # copies are evidence, not a basis to rebuild trusted current state.
        if known is not None:
            _require(pin == known["sha256"] and native == known["object"], "STORE_MISMATCH")
        fields = _readonly_fields(self.database)
        _require(fields["project"] == self.project_id
                 and not self._has_sidecars(), "STORE_MISMATCH")
        final = self.database.lstat()
        _require(_regular(final) and os.path.samestat(opened, final)
                 and opened.st_mtime_ns == final.st_mtime_ns, "STORE_MISMATCH")
        return {**fields, "sha256": pin, "object": native}

    def _seal(self, *, known=None):
        self._guard_directory()
        if os.name != "nt":
            seal = self._seal_inner(known=known)
        else:
            from ._file_personal_r30 import held, Refusal
            try:
                # Reuse FILE's no-delete/no-write-shared native handle pin,
                # reparse rejection, single-link check and creation identity.
                with held(self.database) as (_, marker):
                    seal = self._seal_inner(known=known, native_identity=marker[0])
            except Refusal as exc:
                raise StateError("STORE_MISMATCH") from exc
        self._guard_directory()
        if known is not None:
            _require(seal == known, "STORE_MISMATCH")
        return seal

    def _write_head(self, phase, action, seal, *, checkpoint=None):
        self._guard_directory()
        record = {"schema": "SYNTHETIC-PROJECT-HEAD/1", "phase": phase,
                  "action": action, "serial": self._serial, "sealed": seal}
        if checkpoint is not None:
            record["checkpoint"] = checkpoint
        raw = canonical(record)
        replace = self._head is not None
        if replace:
            old, _ = _read_small(self.head_path, _HEAD_LIMIT)
            _require(old == self._head, "STORE_MISMATCH")
        fd, name = tempfile.mkstemp(prefix=".project-head-", suffix=".tmp", dir=self._root)
        temp = Path(name)
        try:
            with os.fdopen(fd, "wb") as target:
                target.write(raw)
                target.flush()
                os.fsync(target.fileno())
            _publish(temp, self.head_path, replace=replace)
            observed, _ = _read_small(self.head_path, _HEAD_LIMIT)
            _require(observed == raw, "STORE_MISMATCH")
            self._head = raw
        finally:
            if _present(temp):
                temp.unlink()

    def _before_writable(self, op, prior):
        # 098 has no cold-rebind path.
        pass

    def _cas_command(self, expected):
        proposal = Command("1", f"synthetic-observation-{expected+1}",
                           self._session.principal_id, self.project_id, str(expected),
                           "put_record", {"category": "configuration",
                           "id": f"observation-{expected+1}",
                           "body": {"synthetic_revision": expected + 1}})
        return proposal

    def _effect(self, op, *, expected=None, fault=False):
        # Persistent unresolved marker goes down BEFORE the first possible
        # writable SQLite action, including a PRAGMA during a normal W02 open.
        # Prior exact seal remains in the pending marker. No restore/replay.
        prior = self._sealed
        self._blocked = True
        self._serial += 1
        try:
            self._write_head("PENDING", op, prior)
            self._before_writable(op, prior)
            if op != "cas":
                self._authority.set_grant(self._session, read=True, write=True)
            db = State(self.database, self._authority, create=op == "create")
            try:
                if op == "create":
                    db.create_project(self._session)
                elif op == "cas":
                    applied = db.submit(self._session, self._cas_command(expected))
                    _require(applied["revision"] == expected + 1, "UNKNOWN")
                live_revision = db.revision(self._session)
                current = dict(project=self.project_id, lineage=db.lineage,
                               generation=db.generation, write_seq=db._water(),
                               revision=live_revision)
            finally:
                # Physical handle cleanup is not logical writer release.
                db.close()
            if fault:
                return False
            sealed = self._seal()
            _require(all(sealed[k] == v for k, v in current.items()), "UNKNOWN")
            if prior is not None:
                _require(all(sealed[k] == prior[k] for k in ("object", "lineage", "generation")),
                         "UNKNOWN")
                delta = int(op == "cas")
                _require(all(sealed[k] == prior[k] + delta for k in ("write_seq", "revision")),
                         "UNKNOWN")
            self._write_head("SEALED", op, sealed)
            self._sealed = sealed
        except (OSError, sqlite3.Error, StateError):
            return False
        self._blocked = False
        return True

    def handle(self, peer, request, *, fault_after_commit=False):
        """Run one bounded fixture command; no caller-supplied SID or path."""
        with self._lock:
            problem = self._peer_reason(peer)
            if problem:
                return _hold(problem)
            if type(request) is not dict:
                return _hold("INVALID_REQUEST")
            if type(request.get("project_id")) is not str or request["project_id"] != self.project_id:
                return _hold("SCOPE_DENIED")
            op = request.get("op")
            if type(op) is not str or op not in ("create", "open", "cas", "close"):
                return _hold("INVALID_REQUEST")
            keys = {"op", "project_id", "ticket" if op in ("create", "open") else "lease"}
            if op == "cas":
                keys.add("expected_revision")
            if (request.keys() != keys or type(fault_after_commit) is not bool
                    or (op != "cas" and fault_after_commit)):
                return _hold("INVALID_REQUEST")
            if self._blocked:
                return _hold("UNKNOWN")
            if op in ("create", "open"):
                token = request["ticket"]
                approval = self._tickets.get(token) if _valid(_TOKEN, token) else None
                if (approval is None or
                        approval[:4] != (peer, op, self.project_id, self._serial)
                        or approval[-1] <= monotonic()):
                    return _hold("APPROVAL_DENIED")
                del self._tickets[token]
                if self._lease is not None:
                    return _hold("WRITER_HELD")
                try:
                    self._current_head(creating=op == "create")
                    if op == "open":
                        self._seal(known=self._sealed)
                except StateError as error:
                    return _hold(str(error))
                except (OSError, sqlite3.Error):
                    return _hold("STORE_MISMATCH")
                if not self._effect(op):
                    return _hold("UNKNOWN")
                token = secrets.token_hex(32)
                self._lease = peer, token
                return {"status": "OPEN", "lease": token, "revision": self._sealed["revision"]}
            token = request["lease"]
            if not _valid(_TOKEN, token) or (peer, token) != self._lease:
                return _hold("LEASE_DENIED")
            try:
                self._current_head()
                self._seal(known=self._sealed)
            except (OSError, sqlite3.Error, StateError):
                return _hold("STORE_MISMATCH")
            revision = self._sealed["revision"]
            if op == "close":
                # No data write. Tickets from a preceding writer session die.
                self._serial += 1
                self._lease = None
                self._authority.set_grant(self._session)
                return {"status": "CLOSED", "revision": revision}
            expected = request["expected_revision"]
            if type(expected) is not int or expected != revision or revision >= _MAX_REVISION:
                return _hold("REVISION_STALE")
            if not self._effect("cas", expected=expected, fault=fault_after_commit):
                return _hold("UNKNOWN")
            return {"status": "UPDATED", "revision": self._sealed["revision"]}


def _native_process_exited(pid):
    if type(pid) is not int or not 0 < pid <= 0xffffffff or pid == os.getpid():
        return False
    if os.name == "nt":
        from ctypes import get_last_error, WinDLL, wintypes
        kernel = WinDLL("kernel32", use_last_error=True)
        open_process = kernel.OpenProcess
        open_process.argtypes = wintypes.DWORD, wintypes.BOOL, wintypes.DWORD
        open_process.restype = wintypes.HANDLE
        wait = kernel.WaitForSingleObject
        wait.argtypes = wintypes.HANDLE, wintypes.DWORD
        wait.restype = wintypes.DWORD
        close = kernel.CloseHandle
        close.argtypes = (wintypes.HANDLE,)
        close.restype = wintypes.BOOL
        handle = open_process(0x00100000, False, pid)  # SYNCHRONIZE only
        if not handle:
            return get_last_error() == 87  # invalid/nonexistent PID; other errors HOLD
        exited = wait(handle, 0) == 0
        return bool(close(handle)) and exited
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except OSError:
        pass
    return False


def _decode_clean_head(raw):
    try:
        row = json.loads(raw.decode("utf-8"))
        _require(type(row) is dict and raw == canonical(row), "STORE_MISMATCH")
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise StateError("STORE_MISMATCH") from exc
    _require(set(row) == {"schema", "phase", "action", "serial", "sealed", "checkpoint"}
             and row["schema"] == "SYNTHETIC-PROJECT-HEAD/1"
             and row["phase"] == "CLEAN_SHUTDOWN" and row["action"] == "shutdown_clean"
             and type(row["serial"]) is int and 0 < row["serial"] <= 0x7fffffff,
             "STORE_MISMATCH")
    seal = row["sealed"]
    checkpoint = row["checkpoint"]
    _require(type(seal) is dict and set(seal) == {"project", "lineage", "generation",
             "write_seq", "revision", "sha256", "object"}
             and _valid(_TOKEN, seal["sha256"])
             and type(checkpoint) is dict and set(checkpoint) == {
                 "producer_pid", "broker_sid", "candidate_sid", "root_object", "nonce"}
             and _valid(_TOKEN, checkpoint["nonce"]), "STORE_MISMATCH")
    return row


class CleanShutdownProjectBroker(SyntheticProjectBroker):
    """099 opt-in: one synthetic project, an untouched protected control domain.

    The trusted Windows harness checks actual OS SIDs, the ACL, channels, and a
    true prior process exit. Native PID liveness is an extra veto, not authority.
    A crash leaves the exclusive marker and/or PENDING; neither is reclaimable.
    """

    def __init__(self, root, *, broker_sid, candidate_sid, project_id=_PROJECT):
        super().__init__(root, broker_sid=broker_sid,
                         candidate_sid=candidate_sid, project_id=project_id)
        self._broker_sid = broker_sid
        self._owner_pid = os.getpid()
        self._writer_path = self._root / "protected-writer.lock"
        self._retired = False
        self._awaiting_rebind = False
        self._take_writer()
        if self._blocked:
            try:
                self._load_clean()
            except (OSError, sqlite3.Error, StateError):
                # No unsafe recovery or cleanup of an ambiguous fencing marker.
                self._blocked = True

    def _take_writer(self):
        self._guard_directory()
        raw = canonical({"schema": "SYNTHETIC-PROJECT-WRITER/1", "pid": self._owner_pid,
                         "nonce": secrets.token_hex(32)})
        fd, name = tempfile.mkstemp(prefix=".project-writer-", suffix=".tmp", dir=self._root)
        temp = Path(name)
        try:
            with os.fdopen(fd, "wb") as output:
                output.write(raw)
                output.flush()
                os.fsync(output.fileno())
            try:
                _publish(temp, self._writer_path, replace=False)
            except OSError as exc:
                if _present(self._writer_path):
                    raise StateError("WRITER_HELD") from exc
                raise
            observed, info = _read_small(self._writer_path, _HEAD_LIMIT)
            _require(observed == raw, "STORE_MISMATCH")
            self._writer_pin = raw, _identity(info)
        finally:
            if _present(temp):
                temp.unlink()

    def _guard_writer(self):
        _require(not self._retired and self._owner_pid == os.getpid(), "PROCESS_FENCED")
        self._guard_directory()
        raw, info = _read_small(self._writer_path, _HEAD_LIMIT)
        _require((raw, _identity(info)) == self._writer_pin, "PROCESS_FENCED")

    def _load_clean(self):
        self._guard_writer()
        _require(not any(self._root.glob(".project-head-*.tmp")), "STORE_MISMATCH")
        raw, _ = _read_small(self.head_path, _HEAD_LIMIT)
        row = _decode_clean_head(raw)
        cp = row["checkpoint"]
        _require(cp["broker_sid"] == self._broker_sid and cp["candidate_sid"] == self._candidate_sid
                 and cp["root_object"] == list(self._root_id)
                 and _native_process_exited(cp["producer_pid"]), "STORE_MISMATCH")
        self._seal(known=row["sealed"])
        self._head, self._sealed, self._serial = raw, row["sealed"], row["serial"]
        self._awaiting_rebind, self._blocked = True, False

    def _before_writable(self, op, prior):
        self._guard_writer()
        if self._awaiting_rebind:
            _require(op == "open" and prior is not None, "STORE_MISMATCH")
            # The parent has already checked fresh approval and closed bytes,
            # and durably consumed the external clean head as PENDING.
            self._seal(known=prior)
            self._authority._rebind_099_clean_fixture(
                self.database, lineage=prior["lineage"], generation=prior["generation"],
                write_seq=prior["write_seq"], revision=prior["revision"])
            self._awaiting_rebind = False

    def approve(self, peer, *, operation, project_id, selection):
        with self._lock:
            self._guard_writer()
            return super().approve(peer, operation=operation,
                                   project_id=project_id, selection=selection)

    def handle(self, peer, request, *, fault_after_commit=False):
        with self._lock:
            try:
                self._guard_writer()
            except (OSError, StateError):
                return _hold("PROCESS_FENCED")
            return super().handle(peer, request, fault_after_commit=fault_after_commit)

    def mark_unknown(self, peer):
        with self._lock:
            try:
                self._guard_writer()
            except (OSError, StateError):
                return _hold("PROCESS_FENCED")
            return super().mark_unknown(peer)

    def shutdown_clean(self):
        """Explicit trusted stop; no implicit lease abandonment or stale breaking."""
        with self._lock:
            if self._blocked or self._awaiting_rebind:
                return _hold("UNKNOWN")
            if self._lease is not None:
                return _hold("WRITER_HELD")
            if self._sealed is None:
                return _hold("NOT_FOUND")
            try:
                self._guard_writer()
                self._current_head()
                self._seal(known=self._sealed)
                self._tickets.clear()
                self._authority.set_grant(self._session)
                self._authority.fence()
                self._serial += 1
                self._write_head("CLEAN_SHUTDOWN", "shutdown_clean", self._sealed,
                                 checkpoint={"producer_pid": self._owner_pid,
                                             "broker_sid": self._broker_sid,
                                             "candidate_sid": self._candidate_sid,
                                             "root_object": list(self._root_id),
                                             "nonce": secrets.token_hex(32)})
                self._guard_writer()
                self._retired = True
                self._writer_path.unlink()
            except (OSError, sqlite3.Error, StateError):
                self._blocked = True
                return _hold("UNKNOWN")
            return {"status": "CLEAN_SHUTDOWN", "revision": self._sealed["revision"]}


_PROJECT_VERDICT_SCHEMA = "SYNTHETIC-PROJECT-VERDICT/1"
_PROJECT_VERDICT_RECORD = "installed-verdict-100"
_SOURCE_COMMIT = re.compile(r"[0-9a-f]{40}")
_VERDICT_EXIT = {"CANDIDATE_MATCHED": 0, "CANDIDATE_MISMATCH": 3}


@dataclass(frozen=True)
class _VerdictApproval:
    peer: VerifiedPeer
    lease: str
    serial: int
    acl_revision: int
    binding: str
    occurrence: str
    expires: float


class InstalledVerdictProjectBroker(CleanShutdownProjectBroker):
    """Trusted coordinator only: one installed offline result per fixture project.

    The callback is the trusted process observer configured on the protected
    side. It must invoke the verified fixed installation for this occurrence
    under the known ordinary SID, with independently pinned inputs. Never wire
    it to a client-submitted result or treat this protocol as OS attestation.
    """

    def __init__(self, root, *, broker_sid, candidate_sid, source_commit,
                 observe_installed=None, project_id=_PROJECT):
        _require(_valid(_SOURCE_COMMIT, source_commit)
                 and (observe_installed is None or callable(observe_installed)), "SCOPE_DENIED")
        super().__init__(root, broker_sid=broker_sid,
                         candidate_sid=candidate_sid, project_id=project_id)
        self._source_commit = source_commit
        self._observe_installed = observe_installed
        self._verdict_approvals = {}
        self._verdict_record = None

    def handle(self, peer, request, *, fault_after_commit=False):
        # Neither the generic fixture CAS nor a caller-supplied verification
        # record is reachable on this opted-in installed-project trial.
        if type(request) is dict and request.get("op") == "cas":
            return _hold("INVALID_REQUEST")
        return super().handle(peer, request, fault_after_commit=fault_after_commit)

    def _verdict_access(self, peer, project_id, lease, *, write=False):
        self._guard_writer()
        problem = self._peer_reason(peer)
        _require(not problem, problem)
        _require(type(project_id) is str and project_id == self.project_id, "SCOPE_DENIED")
        _require(not self._blocked and not self._awaiting_rebind, "UNKNOWN")
        _require(_valid(_TOKEN, lease) and self._lease == (peer, lease), "LEASE_DENIED")
        self._authority.require(self._session, "write" if write else "read")
        self._current_head()
        self._seal(known=self._sealed)
        return self._sealed["revision"]

    def approve_verdict(self, peer, *, project_id, lease, expected_binding_sha256):
        """Explicit trusted approval; inputs are not read from candidate JSON."""
        with self._lock:
            revision = self._verdict_access(peer, project_id, lease, write=True)
            _require(revision == 0 and self._observe_installed is not None
                     and _valid(_TOKEN, expected_binding_sha256), "APPROVAL_DENIED")
            now = monotonic()
            self._verdict_approvals = {
                key: value for key, value in self._verdict_approvals.items()
                if value.expires > now and value.serial == self._serial
            }
            _require(not self._verdict_approvals, "APPROVAL_DENIED")
            approval = secrets.token_hex(32)
            self._verdict_approvals[approval] = _VerdictApproval(
                peer, lease, self._serial, self._authority.acl_revision,
                expected_binding_sha256, secrets.token_hex(32), now + 60)
            return approval

    def _cas_command(self, expected):
        _require(expected == 0 and self._verdict_record is not None, "APPROVAL_DENIED")
        return Command("1", _PROJECT_VERDICT_RECORD, self._session.principal_id,
                       self.project_id, str(expected), "put_record", {
                           "category": "history", "id": _PROJECT_VERDICT_RECORD,
                           "body": self._verdict_record})

    def associate_verdict(self, peer, *, project_id, lease, approval, fault_after_commit=False):
        """Observe an authorized installed process; no caller supplies a result."""
        with self._lock:
            try:
                revision = self._verdict_access(peer, project_id, lease, write=True)
                _require(revision == 0 and type(fault_after_commit) is bool,
                         "APPROVAL_DENIED")
                grant = self._verdict_approvals.get(approval) if _valid(_TOKEN, approval) else None
                _require(grant is not None and grant.peer == peer and grant.lease == lease
                         and grant.serial == self._serial
                         and grant.acl_revision == self._authority.acl_revision
                         and grant.expires > monotonic(), "APPROVAL_DENIED")
            except StateError as error:
                return _hold(str(error))
            except (OSError, sqlite3.Error):
                return _hold("STORE_MISMATCH")
            del self._verdict_approvals[approval]
            try:
                from .selected_integer_review import _MAX_RESULT, _validate_bound_verdict_bytes
                observed = self._observe_installed(grant.occurrence, grant.binding)
                _require(type(observed) is CompletedProcess and type(observed.stdout) is bytes
                         and 0 < len(observed.stdout) <= _MAX_RESULT
                         and type(observed.stderr) is bytes and observed.stderr == b""
                         and type(observed.returncode) is int, "VERDICT_UNAVAILABLE")
                row, verdict = _validate_bound_verdict_bytes(observed.stdout)
                _require(row["binding_sha256"] == grant.binding
                         and _VERDICT_EXIT[verdict] == observed.returncode,
                         "VERDICT_UNAVAILABLE")
            except Exception:
                # Read-only process observation cannot supply a persistent
                # effect. This consumed approval is never automatically replayed.
                return _hold("VERDICT_UNAVAILABLE")
            try:
                _require(self._verdict_access(peer, project_id, lease, write=True) == 0
                         and grant.serial == self._serial
                         and grant.acl_revision == self._authority.acl_revision
                         and grant.expires > monotonic(), "APPROVAL_DENIED")
            except StateError as error:
                return _hold(str(error))
            except (OSError, sqlite3.Error):
                return _hold("STORE_MISMATCH")
            self._verdict_record = {
                "schema": _PROJECT_VERDICT_SCHEMA, "project_id": self.project_id,
                "occurrence": grant.occurrence, "source_commit": self._source_commit,
                "binding_sha256": grant.binding, "verdict_sha256": digest(observed.stdout),
                "verdict_status": verdict,
            }
            try:
                if not self._effect("cas", expected=0, fault=fault_after_commit):
                    return _hold("UNKNOWN")
            finally:
                self._verdict_record = None
            return {"status": "VERDICT_RECORDED", "revision": self._sealed["revision"]}

    def read_verdict(self, peer, *, project_id, lease):
        """Read only the fixed association from the independently pinned store."""
        with self._lock:
            try:
                revision = self._verdict_access(peer, project_id, lease)
                _require(revision == 1, "VERDICT_UNAVAILABLE")
                with _closing_db(self.database) as db:
                    rows = db.execute("SELECT body FROM record WHERE project=? AND "
                                      "category='history' AND id=?",
                                      (self.project_id, _PROJECT_VERDICT_RECORD)).fetchall()
                _require(len(rows) == 1 and type(rows[0][0]) is bytes
                         and 0 < len(rows[0][0]) <= 1024, "STORE_MISMATCH")
                raw = rows[0][0]
                record = json.loads(raw.decode("utf-8", errors="strict"))
                _require(type(record) is dict and set(record) == {
                    "schema", "project_id", "occurrence", "source_commit",
                    "binding_sha256", "verdict_sha256", "verdict_status",
                } and canonical(record) == raw and record["schema"] == _PROJECT_VERDICT_SCHEMA
                         and record["project_id"] == project_id
                         and record["source_commit"] == self._source_commit
                         and all(_valid(_TOKEN, record[key]) for key in
                                 ("occurrence", "binding_sha256", "verdict_sha256"))
                         and type(record["verdict_status"]) is str
                         and record["verdict_status"] in _VERDICT_EXIT, "STORE_MISMATCH")
                _require(self._verdict_access(peer, project_id, lease) == revision, "STORE_MISMATCH")
                return {"status": "VERDICT_ASSOCIATED", "revision": revision,
                        "association": record}
            except StateError as error:
                return _hold(str(error))
            except (OSError, sqlite3.Error, ValueError, TypeError):
                return _hold("STORE_MISMATCH")

    def revoke(self):
        with self._lock:
            self._verdict_approvals.clear()
            super().revoke()

    def shutdown_clean(self):
        with self._lock:
            receipt = super().shutdown_clean()
            if receipt["status"] == "CLEAN_SHUTDOWN":
                self._verdict_approvals.clear()
            return receipt
