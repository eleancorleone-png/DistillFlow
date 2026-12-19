"""Metadata-only installed Windows project lifecycle under separate coordination.

The embedding trusted coordinator is responsible for getting a new explicit
selection, provisioning/pinning its protected root and installation, and
launching the ordinary process. A command line is not itself a grant.
"""
from contextlib import contextmanager, ExitStack
from hashlib import sha256
import json
import sys
import os
from pathlib import Path
import re
import sqlite3
import tempfile
from threading import Lock
from time import monotonic
import unicodedata
from uuid import UUID

from ._local_project_win import Windows, LocalProjectError, require
from .protected_project_reopen import _identity, _present, _publish, _read_small, _readonly_fields
from .state import FixtureAuthority, Session, State, StateError, canonical

_SID = re.compile(r"S-1-5-21(?:-[0-9]{1,10}){4}")
_CHANNEL = re.compile(r"[0-9a-f]{32}")
_LIMIT = 2048
_OPERATIONS = ("create", "close", "reopen")
_ROLE = "DF-LOCAL-PROJECT/1"
_ACK = b"DF-LOCAL-PROJECT/1 ACK"
_ERROR = b"DF-LOCAL-PROJECT/1 HOLD"
_EXPECTED = (OSError, StateError, sqlite3.Error, ValueError)


def _fixed_diagnostic(stage, exc):
    # These message fragments cross the private observer/witness boundary.
    # Never render exception messages, file locations, SIDs, or project data.
    if type(exc) is LocalProjectError and re.fullmatch(r"[A-Z_]{1,28}",str(exc)):
        detail = str(exc)
    elif isinstance(exc, OSError):
        code = getattr(exc, "winerror", None)
        detail = f"WIN32_{code}" if type(code) is int and 0 <= code <= 65535 else "OS_ERROR"
    elif isinstance(exc, sqlite3.Error):
        code = getattr(exc, "sqlite_errorcode", None)
        detail = f"SQLITE_{code}" if type(code) is int and 0 <= code <= 65535 else "SQLITE_ERROR"
    elif isinstance(exc, StateError):
        detail = "STATE_REFUSED"
    else:
        detail = "INVALID_STATE"
    return stage + "_" + detail

@contextmanager
def _phase(stage):
    try:
        yield
    except _EXPECTED as exc:
        raise LocalProjectError(_fixed_diagnostic(stage,exc)) from exc

def _scope(operation, project_id, name):
    require(type(operation) is str and operation in _OPERATIONS and
            type(project_id) is str and len(project_id) == 36, "PROJECT_SCOPE")
    try:
        uuid = UUID(project_id)
    except ValueError as exc:
        raise LocalProjectError("PROJECT_SCOPE") from exc
    require(str(uuid) == project_id and uuid.variant == "specified in RFC 4122",
            "PROJECT_SCOPE")
    if operation == "create":
        require(type(name) is str and 1 <= len(name) <= 80 and name == name.strip() and
                all(not unicodedata.category(ch).startswith("C") for ch in name)
                and len(name.encode("utf-8")) <= 240, "PROJECT_NAME")
    else:
        require(name is None, "PROJECT_SCOPE")
    return {"protocol":_ROLE, "operation":operation, "project_id":project_id, "name":name}

def _pipe(channel,pid,sid):
    require(type(channel) is str and _CHANNEL.fullmatch(channel) and
            type(pid) is int and 0 < pid <= 0xffffffff and type(sid) is str
            and _SID.fullmatch(sid),"COORDINATOR_SCOPE")
    return r"\\.\pipe\DistillFlowLocalProject101-" + channel

def _write(path,raw,*,replace=False):
    fd, tempname = tempfile.mkstemp(prefix=".protected-", suffix=".tmp", dir=path.parent)
    temp = Path(tempname)
    try:
        with os.fdopen(fd,"wb") as data:
            require(data.write(raw) == len(raw), "WRITE")
            data.flush()
            os.fsync(data.fileno())
        _publish(temp,path,replace=replace)
    finally:
        if _present(temp):
            temp.unlink()

def _storage_fields(folder):
    db = folder / "project.sqlite3"
    require(not any(_present(Path(str(db) + suffix))
                    for suffix in ("-wal","-shm","-journal")), "UNKNOWN")
    before, identity = _read_small(db, 2 * 1024**2)
    fields = _readonly_fields(db)
    after, fresh = _read_small(db, 2 * 1024**2)
    require(before == after and _identity(identity) == _identity(fresh)
            and fields["revision"] == 0, "STORE_MISMATCH")
    return {"db_object":list(_identity(fresh)),"db_sha256":sha256(after).hexdigest(),
            "database":fields}

class LocalProjectCoordinator:
    """One trusted request at a time. The pipe itself is single-use.

    Caller is trusted code. Pass the explicitly approved project and the OS
    PID of the newly launched candidate from that launch, not from its input.
    """
    def __init__(self, root, *, broker_sid, candidate_sid):
        self._win = Windows()
        require(type(broker_sid) is str and _SID.fullmatch(broker_sid)
                and type(candidate_sid) is str and _SID.fullmatch(candidate_sid)
                and candidate_sid != broker_sid and self._win.token() == (broker_sid,True,True),
                "COORDINATOR_IDENTITY")
        self._root, self._broker, self._candidate = Path(root), broker_sid, candidate_sid
        with self._win.protected(self._root,self._broker) as obj:
            self._root_object = obj
        self._used_channels = set()
        self._lock = Lock()
        self._pid = os.getpid()

    def _create(self, folder, project_id):
        auth = FixtureAuthority()  # inner W02 transaction guard; never issuer
        session = Session(self._candidate,project_id)
        auth.set_grant(session,read=True,write=True)
        state = State(folder / "project.sqlite3",auth,create=True)
        try:
            state.create_project(session)
            require(state.revision(session) == 0, "CREATION_UNCONFIRMED")
        finally:
            state.close()
            auth.set_grant(session)
            auth.fence()

    def _operation(self, approved, respond, pid, start):
        operation, project_id = approved["operation"], approved["project_id"]
        folder = self._root / project_id
        head, pending = folder / "protected-head.json", folder / "protected-pending.json"
        guard = folder / "protected-transition.lock"
        binding = {"protocol":_ROLE, "project_id":project_id, "root_object":self._root_object,
                   "broker_sid":self._broker,"candidate_sid":self._candidate}
        # Acquire protected guards before checking project lifecycle state.
        # Acquisition errors have a different private diagnostic than storage.
        with ExitStack() as held:
            with _phase("PROJECT_ACL"):
                if operation == "create":
                    self._win.create_private_child(folder,self._broker)
                obj = held.enter_context(self._win.protected(folder,self._broker))
                guard_obj = held.enter_context(self._win.transition_guard(
                    guard,creating=operation == "create"))
            binding["project_object"] = obj
            binding["guard_object"] = guard_obj
            if operation == "create":
                with _phase("STORE_PREP"):
                    _write(pending,canonical({"phase":"PENDING","operation":operation}))
                with _phase("W02_CREATE"):
                    self._create(folder,project_id)
                with _phase("STORE_SEAL"):
                    persisted = {**binding,"name":approved["name"],"phase":"OPEN",
                                 "seal":_storage_fields(folder),"closed_by":None}
                    require(persisted["seal"]["database"]["project"] == project_id,"STORE_MISMATCH")
            else:
                require({p.name for p in folder.iterdir()} == {"project.sqlite3", head.name, guard.name},
                        "UNKNOWN")
                raw,_ = _read_small(head,8192)
                persisted = json.loads(raw)
                require(type(persisted) is dict and
                        set(persisted) == binding.keys() | {"name","phase","seal","closed_by"}
                        and all(persisted[key] == val for key,val in binding.items())
                        and persisted["phase"] == ("OPEN" if operation == "close" else "CLOSED")
                        and _storage_fields(folder) == persisted["seal"], "STORE_MISMATCH")
                _scope("create",project_id,persisted["name"])
                if operation == "close":
                    require(persisted["closed_by"] is None, "STORE_MISMATCH")
                    _write(pending,canonical({"phase":"PENDING","operation":operation}))
                    persisted["phase"] = "CLOSED"
                    persisted["closed_by"] = [pid,start]
                else:
                    closed = persisted["closed_by"]
                    require(type(closed) is list and len(closed) == 2
                            and all(type(n) is int for n in closed)
                            and 0 < closed[0] <= 0xffffffff and 0 < closed[1] < 2**63
                            and self._win.exited(*closed), "CLOSE_PROCESS_UNCONFIRMED")
            answer = {"project_id":project_id,"name":persisted["name"],"revision":0}
            # Client acknowledges the still-pending receipt; then publish
            # terminal metadata and flush the authenticated final response.
            # Neither a lost early reply nor missing ACK may trigger replay.
            with _phase("PREP_ACK"):
                respond(answer,b"PREP " + canonical(answer))
            if operation != "reopen":
                with _phase("STORE_COMMIT"):
                    _write(head,canonical(persisted),replace=operation == "close")
            with _phase("FINAL_ACK"):
                respond(answer,b"FINAL " + canonical(answer))
            if operation != "reopen":
                with _phase("STORE_COMMIT"):
                    pending.unlink()
            try:
                # Final wire delivery is not atomic with a durable commit.
                # The marker has already been removed from a sealed effect
                # (or no state changed for reopen). A lost reply cannot
                # uncommit the operation and does not authorize any replay.
                respond(answer,b"COMMIT")
            except _EXPECTED as exc:
                raise LocalProjectError("RECEIPT_DELIVERY_UNCONFIRMED") from exc
            return answer

    def serve_once(self, *, operation, project_id, name=None, channel,
                   expected_client_pid, expected_client_start):
        require(os.getpid() == self._pid,"COORDINATOR_FENCED")
        approved = _scope(operation,project_id,name)
        address = _pipe(channel,expected_client_pid,self._candidate)
        require(expected_client_pid != self._pid and type(expected_client_start) is int
                and 0 < expected_client_start < 2**63,"COORDINATOR_SCOPE")
        with self._lock:
            require(len(self._used_channels) < 64 and channel not in self._used_channels,
                    "COORDINATOR_FENCED")
            self._used_channels.add(channel)
            return self._serve(approved,address,expected_client_pid,expected_client_start)

    def _serve(self,approved,address,expected_client_pid,expected_client_start):
        deadline = monotonic() + 15
        with ExitStack() as held:
            with _phase("ROOT_ACL"):
                root_obj = held.enter_context(self._win.protected(self._root,self._broker))
                require(root_obj == self._root_object,"ROOT_REPLACED")
            with _phase("LISTEN"):
                pipe = held.enter_context(self._win.handle(
                    self._win.server(address,self._broker,self._candidate)))
            with _phase("CONNECT"):
                self._win.connect_server(pipe,deadline)
            with _phase("PEER"):
                process = held.enter_context(self._win.peer(
                    pipe,expected_client_pid,expected_client_start,self._candidate))
            try:
                with _phase("REQUEST"):
                    require(self._win.read(pipe,deadline,_LIMIT) == canonical(approved)
                            and monotonic() < deadline
                            and self._win.api.WaitForSingleObject(process,0) == 258,
                            "SCOPE_DENIED")
                def respond(_answer, frame):
                    self._win.send(pipe,frame,deadline)
                    require(self._win.read(pipe,deadline,_LIMIT) == _ACK,"ACK_LOST")
                return self._operation(approved,respond,expected_client_pid,expected_client_start)
            except _EXPECTED as exc:
                try:
                    self._win.send(pipe,_ERROR,deadline)
                except _EXPECTED:
                    pass
                if type(exc) is LocalProjectError:
                    raise
                raise LocalProjectError(_fixed_diagnostic("STORE",exc)) from exc

def request(operation,project_id,name,*,channel,broker_pid,broker_sid):
    try:
        approved = _scope(operation,project_id,name)
        address = _pipe(channel,broker_pid,broker_sid)
        win = Windows()
        sid,elevated,admin = win.token()
        require(sid != broker_sid and not elevated and not admin and os.getpid() != broker_pid,
                "ORDINARY_REQUIRED")
        deadline = monotonic() + 15
        with win.handle(win.connect_client(address,broker_sid,broker_pid,deadline)) as pipe:
            win.send(pipe,canonical(approved),deadline)
            pre = win.read(pipe,deadline,_LIMIT)
            require(pre.startswith(b"PREP "), "HOLD")
            raw = pre[5:]
            answer = json.loads(raw)
            require(type(answer) is dict and set(answer) == {"project_id","name","revision"}
                    and answer["project_id"] == project_id and type(answer["revision"]) is int
                    and answer["revision"] == 0 and canonical(answer) == raw and
                    (operation != "create" or answer["name"] == name),"RESPONSE")
            _scope("create",project_id,answer["name"])
            win.send(pipe,_ACK,deadline)
            require(win.read(pipe,deadline,_LIMIT) == b"FINAL " + raw,"HOLD")
            win.send(pipe,_ACK,deadline)
            require(win.read(pipe,deadline,_LIMIT) == b"COMMIT", "HOLD")
            win.send(pipe,_ACK,deadline)
            win.expect_close(pipe,deadline,_LIMIT)
            return answer
    except _EXPECTED as exc:
        raise LocalProjectError("LOCAL_PROJECT_UNAVAILABLE") from exc


def main(argv):
    try:
        require(len(argv) in (9,11), "ARGUMENTS")
        keys = argv[1::2]
        expected = {"--project-id","--channel","--broker-pid","--broker-sid"}
        if argv[0] == "create":
            expected.add("--name")
        require(len(keys) == len(expected) and set(keys) == expected,"ARGUMENTS")
        opts = dict(zip(keys,argv[2::2]))
        require(re.fullmatch(r"[1-9][0-9]{0,9}",opts["--broker-pid"]),"ARGUMENTS")
        answer = request(argv[0],opts["--project-id"],opts.get("--name"),
                         channel=opts["--channel"],broker_pid=int(opts["--broker-pid"]),
                         broker_sid=opts["--broker-sid"])
        print(json.dumps(answer,ensure_ascii=True,separators=(",",":")))
        return 0
    except (LocalProjectError,KeyboardInterrupt):
        print("LOCAL_PROJECT_UNAVAILABLE",file=sys.stderr)
        return 2
