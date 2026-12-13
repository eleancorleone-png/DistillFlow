"""Bounded Q04 Role R2 tests; raw tokens, SIDs, PIDs, capabilities never logged."""
from contextlib import ExitStack
from dataclasses import replace
import ctypes as ct
from ctypes import wintypes as w
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import q04_status_role_gate as g
from q04_authority import Authority, HOLD, REFS, ROLES
from q04_fileid import held

def rnd():
    return secrets.token_hex(32)

if os.name == "nt":
    sig = g.signature
    CreateFile = sig(g.k, "CreateFileW", w.HANDLE, w.LPCWSTR, w.DWORD, w.DWORD,
                     ct.c_void_p, w.DWORD, w.DWORD, w.HANDLE)
    GetNamedPipeServerProcessId = sig(g.k, "GetNamedPipeServerProcessId", w.BOOL,
                                      w.HANDLE, g.ULONG)
    WriteFile = sig(g.k, "WriteFile", w.BOOL, w.HANDLE, ct.c_void_p, w.DWORD,
                    g.ULONG, ct.c_void_p)
    DuplicateHandle = sig(g.k, "DuplicateHandle", w.BOOL, w.HANDLE, w.HANDLE,
                          w.HANDLE, g.HANDLE_PTR, w.DWORD, w.BOOL, w.DWORD)
    DuplicateTokenEx = sig(g.a, "DuplicateTokenEx", w.BOOL, w.HANDLE, w.DWORD,
                           ct.c_void_p, ct.c_int, ct.c_int, g.HANDLE_PTR)

def peer_fixture():
    try:
        doc = json.loads(sys.stdin.buffer.readline(2048))
        if set(doc) != {"name", "frame", "broker_pid"} or not g.NAME.fullmatch(doc["name"]):
            return 79
        frame = bytes.fromhex(doc["frame"])
        if not (0 < len(frame) <= g.FRAME_SIZE + 2):
            return 79
        handle = CreateFile(doc["name"], 0x00100002, 0, None, 3, 0x00110000, None)
        with g.own(handle):
            broker = w.DWORD()
            if not GetNamedPipeServerProcessId(handle, ct.byref(broker)) or broker.value != doc["broker_pid"]:
                return 79
            sent = w.DWORD()
            buf = ct.create_string_buffer(frame)
            if not WriteFile(handle, buf, len(frame), ct.byref(sent), None) or sent.value != len(frame):
                return 79
            # Notify trusted fixture driver only; broker does not consume proof
            # from stdout. Keep connected process alive through read-only join.
            print("FIXED_PEER_WAITING", flush=True)
            return 0 if sys.stdin.buffer.readline(16) == b"retire\n" else 79
    except (g.GateError, ValueError, OSError, KeyError):
        return 79

class Offline(unittest.TestCase):
    def test_fixed_wire_is_exact(self):
        nn, scope, head = rnd(), rnd(), rnd()
        wire = g.wire(nn, scope, head)
        self.assertTrue(g.fixed_frame_matches(wire, nn, scope, head))
        for invalid in (wire[:-1], wire+b"x", g.wire(rnd(), scope, head),
                        g.wire(nn, rnd(), head), g.wire(nn, scope, rnd())):
            self.assertFalse(g.fixed_frame_matches(invalid, nn, scope, head))
        with self.assertRaises(g.GateError):
            g.wire("0"*64, scope, head)

@unittest.skipUnless(os.name == "nt", "Windows held-process/primary/pipe API")
class Native(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        root = Path(scratch.name).resolve()
        raw = b"W07 Q04 private fixture original"
        (root/"original.raw").write_bytes(raw)
        with held(root/"original.raw") as (_, identity):
            native = identity
        tick = int(time.time())
        self.profile = {"store_id": None, "source_id": native,
                        "key": rnd(), "credentials": {r: rnd() for r in ROLES},
                        "scope": {**{r: rnd() for r in REFS}, "source_size": len(raw),
                                  "source_sha256": hashlib.sha256(raw).hexdigest(),
                                  "start": tick-4, "expiry": tick+300}}
        self.a = Authority(root, self.profile)
        boot = self.a.bootstrap()
        self.assertEqual(boot["status"], "BOOTSTRAPPED_LOCAL_ONLY")
        self.head = boot["head"]
        self.scope = g.scope_hash(self.a)
        self.db = root/"authority.sqlite3"

    def _spawn(self, stack):
        p = subprocess.Popen([sys.executable, "-IB", str(Path(__file__).resolve()),
                              "--fixed-peer"], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        def cleanup():
            if p.poll() is None:
                p.kill()
                p.wait(timeout=5)
            p.stdin.close()
            p.stdout.close()
        stack.callback(cleanup)
        broker = g.GetCurrentProcess()
        dst = w.HANDLE()
        # Parent directly received subprocess handle; reduce it in this process.
        self.assertTrue(DuplicateHandle(broker, int(p._handle), broker, ct.byref(dst),
                                        0x00101000, False, 0))
        held_process = stack.enter_context(g.own(dst.value))
        primary = stack.enter_context(g.open_primary(held_process))
        return p, held_process, primary

    def _case(self, mode):
        with ExitStack() as stack:
            nominated, process, primary = self._spawn(stack)
            pid, birth = g.process_stamp(process)
            stamp = g.token_stamp(primary)
            broker_token = stack.enter_context(g.open_primary(g.GetCurrentProcess()))
            broker_sid = g.token_stamp(broker_token).sid
            self.assertEqual(stamp.sid, broker_sid)   # explicitly same-control fixture
            name, nonce = g.new_name(), rnd()
            pipe = stack.enter_context(g.local_endpoint(name, broker_sid, stamp.sid))
            peer = nominated
            enrolled = primary
            if mode == "other_process":
                peer, _, _ = self._spawn(stack)
            elif mode == "other_token":
                original = stack.enter_context(g.open_primary(process, 0xA))
                copied = w.HANDLE()
                self.assertTrue(DuplicateTokenEx(original, 0x0008, None, 2, 1, ct.byref(copied)))
                enrolled = stack.enter_context(g.own(copied.value))
                self.assertEqual(g.token_stamp(enrolled).sid, stamp.sid)
                self.assertFalse(g.CompareObjectHandles(primary, enrolled))
            head = rnd() if mode == "stale_head" else self.head
            pin = g.RolePin(process, enrolled, pid, birth, stamp, "W", self.scope,
                            head, nonce, g.GetTickCount64() + 9500)
            if mode == "wrong_role":
                with self.assertRaises(g.GateError):
                    g.StatusGate(self.a, replace(pin, role="E"), pipe)
                return
            candidate = g.StatusGate(self.a, pin, pipe)
            frame = g.wire(rnd() if mode == "wrong_frame" else nonce, self.scope, head)
            if mode == "oversize":
                frame += b"!"
            doc = {"name": name, "frame": frame.hex(), "broker_pid": os.getpid()}
            peer.stdin.write(json.dumps(doc).encode() + b"\n")
            peer.stdin.flush()
            before = self.db.read_bytes()
            with patch.object(self.a, "request", wraps=self.a.request) as actual:
                answer = candidate.run_once()
                second = candidate.run_once()
                # Exactly one bounded actual R1 status on verified matched
                # path or a genuine stale read; every identity mismatch stops
                # before any authority call.
                self.assertEqual(actual.call_count, 1 if mode in ("positive", "stale_head") else 0)
                if actual.call_count:
                    self.assertEqual(actual.call_args.args[0]["op"], "status")
                    self.assertEqual(actual.call_args.args[0]["role"], "W")
            self.assertEqual(self.db.read_bytes(), before)
            self.assertEqual(second["status"], HOLD)
            self.assertEqual(answer["effect"], "NONE")
            self.assertFalse(answer["dispatch_authorized"])
            if mode == "positive":
                self.assertEqual(answer["status"], "BOUND_W_STATUS_READ_ONLY")
                self.assertEqual(answer["authority_phase"], "REGISTERED")
            else:
                self.assertEqual(answer["status"], HOLD)
            peer.stdin.write(b"retire\n")
            peer.stdin.flush()
            self.assertEqual(peer.wait(timeout=5), 0)
            self.assertEqual(peer.stdout.read().splitlines(), [b"FIXED_PEER_WAITING"])

    def test_join_real_authority_read(self):
        self._case("positive")

    def test_different_process_same_sid_denied_before_authority(self):
        self._case("other_process")

    def test_different_primary_same_sid_denied_before_authority(self):
        self._case("other_token")

    def test_wrong_role_no_authority(self):
        self._case("wrong_role")

    def test_wrong_nonce_no_authority(self):
        self._case("wrong_frame")

    def test_oversize_no_authority(self):
        self._case("oversize")

    def test_stale_head_holds_no_db_changes(self):
        self._case("stale_head")

if __name__ == "__main__":
    if sys.argv[1:] == ["--fixed-peer"]:
        raise SystemExit(peer_fixture())
    unittest.main()
