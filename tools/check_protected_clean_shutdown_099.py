"""Hosted 099 witness: privileged test relay + ordinary pinned candidate over stdio."""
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


def run_broker(cfg, mode):
    root, repo = Path(cfg["protected"]), Path(cfg["repository"])
    need(token_sids("/user") == {cfg["broker_sid"]} and cfg["broker_sid"] != cfg["candidate_sid"]
         and elevated(), "BROKER_TOKEN")
    sys.path.insert(0, str(repo))
    from distillflow.protected_project_reopen import CleanShutdownProjectBroker, VerifiedPeer
    from distillflow.state import StateError
    try:
        broker = CleanShutdownProjectBroker(root, broker_sid=cfg["broker_sid"],
                                            candidate_sid=cfg["candidate_sid"], project_id=PROJECT)
    except StateError as exc:
        if mode == "rival" and str(exc) == "WRITER_HELD":
            send({"kind": "rival-denied", "pid": os.getpid(), "reason": "WRITER_HELD"})
            return
        raise
    need(mode in {"broker-a", "broker-b"}, "RIVAL_GOT_WRITER")
    old_path = root / "witness-closed-rev0.sqlite3"
    registered, outstanding, leases = {}, {}, {}
    proofs = set()
    current = old_bytes = pinned_head = unknown_pins = clean_before = None

    def read_closed(path):
        need(path.is_file() and not any(Path(str(path) + suffix).exists()
             for suffix in ("-wal", "-shm", "-journal")), "CLOSED_DATABASE_REQUIRED")
        data = path.read_bytes()
        need(0 < len(data) <= 2 * 1024 * 1024, "FIXTURE_BOUND")
        return data

    def revision(path):
        read_closed(path)
        conn = sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)
        try:
            rows = conn.execute("SELECT id, revision FROM project").fetchall()
            need(len(rows) == 1 and rows[0][0] == PROJECT and type(rows[0][1]) is int, "PROJECT_IDENTITY")
            return rows[0][1]
        finally:
            conn.close()

    def pins():
        return (sha256(read_closed(broker.database)).digest(),
                sha256(broker.head_path.read_bytes()).digest())

    if mode == "broker-b":
        clean_before = pins()
        clean = json.loads(broker.head_path.read_bytes())
        need(clean.get("phase") == "CLEAN_SHUTDOWN" and clean.get("sealed", {}).get("revision") == 1
             and revision(broker.database) == 1, "CLEAN_EXTERNAL_ANCHOR")

    def peer(env):
        pid, channel = env["pid"], env["channel"]
        need(type(pid) is int and pid > 0 and type(channel) is str
             and re.fullmatch("[0-9a-f]{32}", channel), "TRANSPORT_PEER")
        need(registered.setdefault(channel, pid) == pid, "TRANSPORT_BINDING")
        return VerifiedPeer(cfg["candidate_sid"], channel)

    def approved(p, operation):
        ticket = broker.approve(p, operation=operation, project_id=PROJECT, selection=broker.database)
        need(type(ticket) is str and re.fullmatch("[0-9a-f]{64}", ticket), "APPROVAL_RESULT")
        return ticket

    def offer(env):
        case, ch = env["case"], env["channel"]
        p = peer(env)
        need(ch not in outstanding, "PENDING_OFFER")
        allowed = {"create", "update-open", "cas", "close"} if mode == "broker-a" else {
            "fresh-open", "close", "old-db", "fault-open", "fault", "fault-replay"}
        need(case in allowed, "CASE_SCOPE")
        if case in {"create", "update-open", "fresh-open", "old-db", "fault-open"}:
            op = "create" if case == "create" else "open"
            req = {"op": op, "project_id": PROJECT, "ticket": approved(p, op)}
        else:
            need(ch in leases, "LEASE_REQUIRED")
            lease, rev = leases[ch]
            req = {"op": "close" if case == "close" else "cas", "project_id": PROJECT, "lease": lease}
            if case != "close":
                req["expected_revision"] = rev
        outstanding[ch] = (case, req)
        return {"kind": "offer", "request": req}

    def dispatch(env):
        nonlocal unknown_pins
        p, ch = peer(env), env["channel"]
        need(ch in outstanding, "NO_OFFER")
        case, req = outstanding.pop(ch)
        need(req == env["request"], "REQUEST_CHANGED")
        previous = pins() if case == "old-db" else None
        ret = broker.handle(p, req, fault_after_commit=True) if case == "fault" else broker.handle(p, req)
        expected_open = {"create": 0, "update-open": 0, "fresh-open": 1, "fault-open": 1}
        if case in expected_open:
            need(ret.get("status") == "OPEN" and ret.get("revision") == expected_open[case]
                 and type(ret.get("lease")) is str, "REOPEN_REVISION")
            leases[ch] = ret["lease"], ret["revision"]
            if case == "fresh-open":
                new_head = json.loads(broker.head_path.read_bytes())
                need(new_head.get("phase") == "SEALED" and new_head.get("sealed", {}).get("revision") == 1
                     and "checkpoint" not in new_head and pins()[1] != clean_before[1], "CLEAN_CHECKPOINT_CONSUMED")
        elif case == "close":
            need(ret == {"status": "CLOSED", "revision": leases[ch][1]}, "LOGICAL_CLOSE")
            del leases[ch]
        elif case == "cas":
            need(ret == {"status": "UPDATED", "revision": 1}, "CAS_BEFORE_SHUTDOWN")
            leases[ch] = leases[ch][0], 1
        elif case == "old-db":
            need(ret == {"status": "HOLD", "reason": "STORE_MISMATCH"}
                 and pins() == previous and revision(broker.database) == 0, "OLD_COPY_CHANGED_OR_ADMITTED")
        elif case == "fault":
            head = json.loads(broker.head_path.read_bytes())
            need(ret == {"status": "HOLD", "reason": "UNKNOWN"}
                 and head.get("phase") == "PENDING" and head.get("sealed", {}).get("revision") == 1
                 and revision(broker.database) == 2, "PENDING_NOT_DURABLE")
            unknown_pins = pins()
        elif case == "fault-replay":
            need(ret == {"status": "HOLD", "reason": "UNKNOWN"} and pins() == unknown_pins,
                 "PENDING_REPLAY_CHANGED_STATE")
        else:
            raise Hold("UNEXPECTED_RESPONSE")
        proofs.add(case)
        return {"kind": "step", "case": case, "status": ret["status"]}

    send({"kind": "broker-ready", "pid": os.getpid()})
    while (d := line()) is not None:
        kind = d["kind"]
        if kind == "offer":
            send(offer(d)); continue
        if kind == "dispatch":
            send(dispatch(d)); continue
        if kind == "shutdown-while-leased" and mode == "broker-a":
            before = pins()
            need(bool(leases) and broker.shutdown_clean() == {"status": "HOLD", "reason": "WRITER_HELD"}
                 and pins() == before, "STOP_WHILE_LEASED")
        elif kind == "snapshot" and mode == "broker-a":
            need(not leases and not outstanding and revision(broker.database) == 0, "SNAPSHOT_STATE")
            with old_path.open("xb") as out:
                out.write(read_closed(broker.database))
            need(revision(old_path) == 0, "AUTHENTIC_PRIOR_DB")
        elif kind == "park" and mode == "broker-a":
            ticket = approved(peer(d), "open")
            send({"kind": "parked", "ticket": ticket})
            continue
        elif kind == "shutdown" and mode == "broker-a":
            need(not leases and not outstanding and {"create", "close", "cas", "snapshot", "shutdown-while-leased"} <= proofs
                 and revision(broker.database) == 1, "SHUTDOWN_PRECONDITION")
            result = broker.shutdown_clean()
            head = json.loads(broker.head_path.read_bytes())
            need(result == {"status": "CLEAN_SHUTDOWN", "revision": 1}
                 and head.get("phase") == "CLEAN_SHUTDOWN" and head.get("sealed", {}).get("revision") == 1
                 and head.get("checkpoint", {}).get("producer_pid") == os.getpid(), "SHUTDOWN_CHECKPOINT")
            send({"kind": "shutdown", "revision": 1, "checkpoint_verified": True})
            return
        elif kind == "acl" and mode == "broker-b":
            need(revision(broker.database) == 1 and broker.head_path.is_file(), "PROTECTED_FILES_EXIST")
        elif kind == "replay-old-ticket" and mode == "broker-b":
            need("fresh-open" in proofs, "FRESH_CONSENT_FIRST")
            prev = pins()
            rejected = broker.handle(peer(d), {"op": "open", "project_id": PROJECT, "ticket": d["ticket"]})
            need(rejected == {"status": "HOLD", "reason": "APPROVAL_DENIED"} and pins() == prev, "OLD_TICKET_EFFECT")
        elif kind == "substitute" and mode == "broker-b":
            need(not leases and not outstanding and "close" in proofs and revision(broker.database) == 1
                 and revision(old_path) == 0, "AUTHENTIC_ROLLBACK_SETUP")
            old_bytes, current = read_closed(old_path), read_closed(broker.database)
            pinned_head = pins()[1]
            need(old_bytes != current, "IDENTICAL_PRIOR_DB")
            broker.database.write_bytes(old_bytes)
            need(read_closed(broker.database) == old_bytes and pins()[1] == pinned_head, "ROLLBACK_NOT_EXERCISED")
        elif kind == "restore-test" and mode == "broker-b":
            need("old-db" in proofs and read_closed(broker.database) == old_bytes
                 and pins()[1] == pinned_head, "ROLLBACK_REJECT_NOT_OBSERVED")
            broker.database.write_bytes(current)
            need(revision(broker.database) == 1 and pins()[1] == pinned_head, "TRUSTED_FIXTURE_RESET")
        elif kind == "finish" and mode == "broker-b":
            need({"acl", "fresh-open", "replay-old-ticket", "close", "old-db", "fault", "fault-replay"} <= proofs,
                 "NATIVE_EVIDENCE_MISSING")
            need(broker.shutdown_clean() == {"status": "HOLD", "reason": "UNKNOWN"}
                 and pins() == unknown_pins, "PENDING_MUST_NOT_CLEAN_SHUTDOWN")
            send({"kind": "report", "status": "PASS_CLEAN_SYNTHETIC_NATIVE",
                  "cold_reopen_revision": 1, "protected_db_head_access_denied": True,
                  "clean_checkpoint_observed_and_consumed": True,
                  "old_ticket_denied": True, "older_authentic_db_denied": True,
                  "pending_unknown_unmodified": True, "shutdown_while_leased_denied": True, "broker_sid_enforced_in_both_processes": True,
                  "non_planned_crash_recovery": False, "formal_acceptance": False})
            return
        else:
            raise Hold("RELAY_COMMAND")
        proofs.add(kind)
        send({"kind": "step", "case": kind, "status": "OK"})
    raise Hold("UNFINISHED")


def main():
    need(os.name == "nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode, "HOST_REQUIRED")
    cfg = json.loads(os.environ.pop("DF099_TEST_BOOT"))
    mode, = sys.argv[1:]
    if mode == "candidate":
        client(cfg)
    else:
        need(mode in {"broker-a", "broker-b", "rival"}, "MODE")
        run_broker(cfg, mode)


if __name__ == "__main__":
    try:
        main()
    except Hold as exc:
        print("DF099_WITNESS_HOLD:" + str(exc), file=sys.stderr, flush=True)
        sys.exit(2)
    except Exception as exc:
        # Only a fixed type label, never raw values, paths, response or credentials.
        names = {"TypeError", "KeyError", "ValueError", "OSError", "PermissionError", "StateError",
                 "AttributeError", "FileNotFoundError", "TimeoutExpired", "ModuleNotFoundError"}
        name = type(exc).__name__
        print("DF099_WITNESS_HOLD:" + (name if name in names else "UNCLASSIFIED"), file=sys.stderr, flush=True)
        sys.exit(2)
