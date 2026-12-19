"""Hosted 098 witness: privileged test relay + ordinary pinned candidate over stdio."""
import csv
import ctypes
from ctypes import wintypes
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys

PROJECT = "synthetic-project"
OPS = {"create", "open", "cas", "close"}
_LIMIT = 4096


class Hold(RuntimeError):
    pass


def need(ok, tag):
    if not ok:
        raise Hold(tag)


def line():
    b = sys.stdin.buffer.readline(_LIMIT + 1)
    if not b:
        return None
    need(len(b) <= _LIMIT and b.endswith(b"\n"), "LINE_BOUND")
    def unique(pairs):
        obj = dict(pairs)
        need(len(obj) == len(pairs), "DUPLICATE_FIELD")
        return obj
    return json.loads(b.decode("ascii"), object_pairs_hook=unique)


def send(obj):
    wire = json.dumps(obj, separators=(",", ":"), ensure_ascii=True)
    need(len(wire) < _LIMIT, "RESULT_BOUND")
    print(wire, flush=True)


def elevated():
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel.GetCurrentProcess.argtypes = ()
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle.restype = wintypes.BOOL
    adv.OpenProcessToken.argtypes = (wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE))
    adv.OpenProcessToken.restype = wintypes.BOOL
    adv.GetTokenInformation.argtypes = (wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID,
                                        wintypes.DWORD, ctypes.POINTER(wintypes.DWORD))
    adv.GetTokenInformation.restype = wintypes.BOOL
    token = wintypes.HANDLE()
    need(adv.OpenProcessToken(kernel.GetCurrentProcess(), 8, ctypes.byref(token)), "TOKEN_OPEN")
    try:
        field, size = wintypes.DWORD(), wintypes.DWORD()
        need(adv.GetTokenInformation(token, 20, ctypes.byref(field), ctypes.sizeof(field),
                                     ctypes.byref(size)), "TOKEN_ELEVATION")
        return bool(field.value)
    finally:
        kernel.CloseHandle(token)


def token_sids(flag):
    executable = Path(os.environ["SYSTEMROOT"]) / "System32" / "whoami.exe"
    result = subprocess.run([str(executable), flag, "/fo", "csv", "/nh"],
                            env={"SYSTEMROOT": os.environ["SYSTEMROOT"]}, stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=15)
    need(result.returncode == 0 and not result.stderr, "WHOAMI")
    return {val for row in csv.reader(result.stdout.decode("ascii", errors="replace").splitlines())
            for val in row if re.fullmatch(r"S-[0-9-]+", val)}


def file_denied(path, mode):
    try:
        fd = os.open(path, mode | os.O_BINARY)
    except PermissionError as exc:
        return getattr(exc, "winerror", None) in (None, 5)
    except FileNotFoundError:
        # Protected fixtures must actually exist on this probe.
        return False
    else:
        os.close(fd)
        return False


def dir_add_file_denied(path):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                   wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle.restype = wintypes.BOOL
    # FILE_ADD_FILE access, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS; no write is attempted.
    handle = kernel.CreateFileW(str(path), 2, 7, None, 3, 0x02000000, None)
    if handle == ctypes.c_void_p(-1).value:
        return ctypes.get_last_error() == 5
    kernel.CloseHandle(handle)
    return False


def client(cfg):
    user, groups = token_sids("/user"), token_sids("/groups")
    need(user == {cfg["candidate_sid"]} and cfg["candidate_sid"] != cfg["broker_sid"]
         and "S-1-5-32-545" in groups and "S-1-5-32-544" not in groups
         and not elevated(), "ORDINARY_TOKEN")
    send({"kind": "hello", "pid": os.getpid(), "ordinary": True, "elevated": False})
    while (req := line()) is not None:
        if req == {"kind": "stop"}:
            return
        if req == {"kind": "probe"}:
            root = Path(cfg["protected"])
            db, head = root / "project.sqlite3", root / "protected-head.json"
            flags = {"root_add_denied": dir_add_file_denied(root),
                     "db_read_denied": file_denied(db, os.O_RDONLY),
                     "db_write_denied": file_denied(db, os.O_WRONLY),
                     "head_read_denied": file_denied(head, os.O_RDONLY),
                     "head_write_denied": file_denied(head, os.O_WRONLY)}
            need(all(flags.values()), "ACL_DIRECT_ACCESS")
            send({"kind": "acl", **flags})
            continue
        need(set(req) == {"kind", "request"} and req["kind"] == "offer"
             and type(req["request"]) is dict and req["request"].get("op") in OPS, "CLIENT_OFFER")
        # The pinned test client stands for a user selection; never asks for a live operation.
        send({"kind": "request", "request": req["request"]})


def report(cfg):
    root, repo = Path(cfg["protected"]), Path(cfg["repository"])
    need(token_sids("/user") == {cfg["broker_sid"]} and cfg["broker_sid"] != cfg["candidate_sid"]
         and elevated(), "BROKER_TOKEN")
    sys.path.insert(0, str(repo))
    from distillflow.protected_project_reopen import SyntheticProjectBroker, VerifiedPeer
    broker = SyntheticProjectBroker(root, broker_sid=cfg["broker_sid"], candidate_sid=cfg["candidate_sid"],
                                    project_id=PROJECT)
    registered, outstanding, leases, previous = {}, {}, {}, {}
    acl_seen = False
    old = current = head_pin = None
    uncertain_pins = None
    proofs = set()

    def peer(env):
        pid, channel = env["pid"], env["channel"]
        need(type(pid) is int and pid > 0 and type(channel) is str
             and re.fullmatch("[0-9a-f]{32}", channel), "TRANSPORT_PEER")
        if channel not in registered:
            need(pid not in registered.values(), "FRESH_PROCESS_PID")
            registered[channel] = pid
        need(registered[channel] == pid, "TRANSPORT_BINDING")
        return VerifiedPeer(cfg["candidate_sid"], channel)

    def offer(env):
        label = env["case"]
        p, channel = peer(env), env["channel"]
        need(channel not in outstanding, "OUTSTANDING_OFFER")
        request = None
        if label in ("create", "rival", "reopen", "old", "fault-open", "pending", "wrong-project"):
            action = "create" if label == "create" else "open"
            ticket = broker.approve(p, operation=action, project_id=PROJECT, selection=broker.database)
            if isinstance(ticket, dict):
                need(ticket.get("status") == "HOLD" and label in {"rival", "old", "pending"}, "APPROVAL_HOLD")
                proofs.add(label)
                return {"kind": "early-hold", "case": label}
            need(type(ticket) is str and ticket, "APPROVAL_RESULT")
            request = {"op": action, "project_id": "other-project" if label == "wrong-project" else PROJECT,
                       "ticket": ticket}
        elif label in ("cas", "stale", "fault", "fault-replay", "close"):
            need(channel in leases, "LOCAL_LEASE")
            request = {"op": "close" if label == "close" else "cas", "project_id": PROJECT,
                       "lease": leases[channel]}
            if label != "close":
                request["expected_revision"] = previous[channel] + int(label == "stale")
        else:
            raise Hold("CASE_LABEL")
        outstanding[channel] = (label, request)
        return {"kind": "offer", "request": request}

    def dispatch(env):
        nonlocal uncertain_pins
        p, channel = peer(env), env["channel"]
        need(channel in outstanding and type(env["request"]) is dict, "REQUEST_SHAPE")
        label, request = outstanding.pop(channel)
        need(request == env["request"], "REQUEST_CHANGED")
        result = broker.handle(p, request, fault_after_commit=True) if label == "fault" else broker.handle(p, request)
        need(type(result) is dict, "BROKER_RESULT")
        expected = {"create": "OPEN", "reopen": "OPEN", "fault-open": "OPEN", "cas": "UPDATED",
                    "close": "CLOSED", "rival": "HOLD", "old": "HOLD", "wrong-project": "HOLD", "stale": "HOLD",
                    "fault-replay": "HOLD",
                    "fault": "HOLD", "pending": "HOLD", "revoked": "HOLD"}[label]
        need(result.get("status") == expected, "BROKER_STATUS_" + label.upper().replace("-", "_"))
        reasons = {"rival": "WRITER_HELD", "old": "STORE_MISMATCH", "wrong-project": "SCOPE_DENIED",
                   "fault": "UNKNOWN", "fault-replay": "UNKNOWN", "pending": "UNKNOWN", "revoked": "REVOKED",
                   "stale": "REVISION_STALE"}
        if label in reasons:
            need(result.get("reason") == reasons[label], "BROKER_REASON_" + label.upper().replace("-", "_"))
        if label in {"create", "reopen", "fault-open"}:
            need(type(result.get("lease")) is str and result["lease"] and type(result.get("revision")) is int,
                 "OPEN_SHAPE")
            need(result["revision"] == (1 if label == "fault-open" else 0), "OPEN_REVISION")
            leases[channel], previous[channel] = result["lease"], result["revision"]
        elif label == "cas":
            need(result.get("revision") == previous[channel] + 1, "CAS_ADVANCE")
            previous[channel] = result["revision"]
        elif label == "close":
            need(result.get("revision") == previous[channel], "CLOSE_REVISION")
            del leases[channel], previous[channel]
        if label == "fault":
            head = json.loads(broker.head_path.read_bytes())
            need(head["phase"] == "PENDING" and head["action"] == "cas"
                 and head["sealed"]["revision"] == 1 and not broker._has_sidecars(), "DURABLE_PENDING")
            conn = sqlite3.connect(broker.database.as_uri() + "?mode=ro&immutable=1", uri=True)
            try:
                need(conn.execute("SELECT id,revision FROM project").fetchall() == [(PROJECT, 2)],
                     "CAS_REALLY_COMMITTED_BEFORE_PENDING")
            finally:
                conn.close()
            uncertain_pins = (sha256(broker.database.read_bytes()).digest(),
                              sha256(broker.head_path.read_bytes()).digest())
        elif label in ("fault-replay", "pending", "revoked"):
            need(uncertain_pins == (sha256(broker.database.read_bytes()).digest(),
                                   sha256(broker.head_path.read_bytes()).digest()), "NO_PENDING_EFFECT")
        proofs.add(label)
        return {"kind": "step", "case": label, "status": expected}

    def closed_db():
        need(not leases and not outstanding and broker.database.is_file()
             and not Path(str(broker.database) + "-wal").exists()
             and not Path(str(broker.database) + "-shm").exists(), "CLOSED_DB_REQUIRED")
        return broker.database.read_bytes()

    send({"kind": "broker-ready"})
    while (data := line()) is not None:
        kind = data["kind"]
        if kind == "offer":
            send(offer(data))
        elif kind == "dispatch":
            send(dispatch(data))
        elif kind == "wrong-path":
            from distillflow.state import StateError
            try:
                broker.approve(peer(data), operation="open", project_id=PROJECT, selection=root / "other.sqlite3")
            except StateError as exc:
                need(str(exc) == "SCOPE_DENIED", "WRONG_PATH")
            else:
                raise Hold("WRONG_PATH_ACCEPTED")
            proofs.add("wrong-path")
            send({"kind": "step", "case": "wrong-path", "status": "OK"})
        elif kind == "acl":
            need(set(data) == {"kind", "ordinary_proof"} and data["ordinary_proof"] is True, "ACL_REPORT")
            expect = closed_db()
            need(expect and broker.head_path.is_file(), "PROTECTED_FILES_EXIST")
            acl_seen = True
            send({"kind": "step", "case": "acl", "status": "OK"})
        elif kind == "snapshot":
            need(old is None and "close" in proofs, "FIRST_SNAPSHOT")
            old = closed_db()
            send({"kind": "step", "case": "snapshot", "status": "OK"})
        elif kind == "substitute":
            need(old is not None and current is None and "cas" in proofs, "SUBSTITUTION_SETUP")
            current = closed_db()
            need(sha256(current).digest() != sha256(old).digest(), "GENUINE_DIFFERENT_COPY")
            head_pin = sha256(broker.head_path.read_bytes()).digest()
            broker.database.write_bytes(old)  # trusted harness fixture, not the production protocol
            need(closed_db() == old and sha256(broker.head_path.read_bytes()).digest() == head_pin,
                 "SUBSTITUTION_ACTUAL")
            send({"kind": "step", "case": "substitute", "status": "OK"})
        elif kind == "restore-test":
            need("old" in proofs and closed_db() == old and sha256(broker.head_path.read_bytes()).digest() == head_pin,
                 "NO_AUTOMATIC_FALLBACK")
            broker.database.write_bytes(current)  # explicit fixture reset only
            need(closed_db() == current and sha256(broker.head_path.read_bytes()).digest() == head_pin, "RESET_EXACT")
            send({"kind": "step", "case": "restore-test", "status": "OK"})
        elif kind == "wrong-peer":
            denied = broker.handle(VerifiedPeer(cfg["broker_sid"], "wrong-peer"),
                                   {"op": "open", "project_id": PROJECT, "ticket": "not-accepted"})
            need(denied == {"status": "HOLD", "reason": "PEER_DENIED"}, "WRONG_PEER")
            proofs.add("wrong-peer")
            send({"kind": "step", "case": "wrong-peer", "status": "OK"})
        elif kind == "revoke":
            p = peer(data)
            ticket = broker.approve(p, operation="open", project_id=PROJECT, selection=broker.database)
            need(type(ticket) is str and ticket, "REVOKE_PRIOR_APPROVAL")
            broker.revoke()
            request = {"op": "open", "project_id": PROJECT, "ticket": ticket}
            outstanding[data["channel"]] = ("revoked", request)
            send({"kind": "offer", "request": request})
        elif kind == "finish":
            need(acl_seen and {"create", "rival", "reopen", "cas", "close", "old", "fault-open",
                               "wrong-project", "wrong-path", "fault", "fault-replay", "pending", "wrong-peer", "revoked",
                               "stale"} <= proofs and len(registered) >= 6,
                 "MISSING_ACCEPTANCE")
            send({"kind": "report", "status": "PASS_SYNTHETIC_NATIVE", "distinct_os_roles": True,
                  "fresh_candidate_processes": len(registered), "direct_protected_access_denied": True,
                  "reopened_same_project": True, "old_copy_denied": True, "second_writer_denied": True,
                  "wrong_project_denied": True, "wrong_path_denied": True, "wrong_peer_denied": True,
                  "revoked_prior_approval_denied": True, "stale_revision_denied": True,
                  "fault_sql_already_committed": True, "fault_replay_no_effect": True,
                  "normal_cas": True, "pending_unknown_denied": True,
                  "broker_restart_proved": False, "formal_acceptance": False})
            return
        else:
            raise Hold("RELAY_COMMAND")
    raise Hold("UNFINISHED")


def main():
    need(os.name == "nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode, "HOST_REQUIRED")
    cfg = json.loads(os.environ.pop("DF098_TEST_BOOT"))
    mode, = sys.argv[1:]
    if mode == "candidate":
        client(cfg)
    elif mode == "broker":
        report(cfg)
    else:
        raise Hold("MODE")


if __name__ == "__main__":
    try:
        main()
    except Hold as exc:
        print("DF098_WITNESS_HOLD:" + str(exc), file=sys.stderr, flush=True)
        sys.exit(2)
    except Exception as exc:
        # Only a fixed type label, never raw values, paths, response or credentials.
        names = {"TypeError", "KeyError", "ValueError", "OSError", "PermissionError", "StateError",
                 "AttributeError", "FileNotFoundError", "TimeoutExpired", "ModuleNotFoundError"}
        name = type(exc).__name__
        print("DF098_WITNESS_HOLD:" + (name if name in names else "UNCLASSIFIED"), file=sys.stderr, flush=True)
        sys.exit(2)
