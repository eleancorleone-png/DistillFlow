"""Isolated Windows CNG signatures and a TEMPORARY co-resident SQLite witness.

The fixture deliberately reflects request fields as an assumed admission and
is never a production authority. No real target, ticket, key or role is used.
"""
from contextlib import closing
import ctypes as c
from dataclasses import replace
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch
import weakref

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import state_continuity_r26 as v

P, T, B, C, E = (bytes([n]) * 32 for n in range(1, 6))
SCOPE = P, T, B, 1


class Witness:
    def __init__(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = (Path(self.temp.name) / "witness.db").resolve()
        with closing(sqlite3.connect(self.path)) as db:
            db.executescript(v.SCHEMA)
            db.execute("INSERT INTO incarnation VALUES(1,?)", (E,))
            db.commit()
        self.store = v.WitnessStore(self.path, E)
        self.lib = lib = c.WinDLL("bcrypt.dll", winmode=0x800)
        ptr, num = c.c_void_p, c.c_uint32
        ref, out = c.POINTER(ptr), c.POINTER(num)
        lib.BCryptOpenAlgorithmProvider.argtypes = [ref, c.c_wchar_p, c.c_wchar_p, num]
        lib.BCryptCloseAlgorithmProvider.argtypes = [ptr, num]
        lib.BCryptGenerateKeyPair.argtypes = [ptr, ref, num, num]
        lib.BCryptFinalizeKeyPair.argtypes = [ptr, num]
        lib.BCryptDestroyKey.argtypes = [ptr]
        lib.BCryptExportKey.argtypes = [ptr, ptr, c.c_wchar_p, ptr, num, out, num]
        lib.BCryptSignHash.argtypes = [ptr, ptr, ptr, num, ptr, num, out, num]
        alg, self.handle = ptr(), ptr()
        v._need(lib.BCryptOpenAlgorithmProvider(c.byref(alg), "ECDSA_P256", None, 0) == 0)
        weakref.finalize(self, lib.BCryptCloseAlgorithmProvider, alg, 0)
        v._need(lib.BCryptGenerateKeyPair(alg, c.byref(self.handle), 256, 0) == 0)
        weakref.finalize(self, lib.BCryptDestroyKey, self.handle)
        v._need(lib.BCryptFinalizeKeyPair(self.handle, 0) == 0)
        buf, n = c.create_string_buffer(72), num()
        v._need(lib.BCryptExportKey(self.handle, None, "ECCPUBLICBLOB", buf, 72, c.byref(n), 0)
                == 0 and n.value == 72)
        self.key = buf.raw[8:]
        self.frames = []

    def sign(self, data):
        buf, n = c.create_string_buffer(64), c.c_uint32()
        v._need(self.lib.BCryptSignHash(self.handle, None, v.sha256(data).digest(), 32,
                                       buf, 64, c.byref(n), 0) == 0 and n.value == 64)
        return buf.raw

    def exchange(self, frame):
        self.frames.append(frame)
        op, lane, _, project, ticket, binding, floor, *_ = v._FRAME.unpack_from(frame, len(v._TAG))
        lane = {i: name for name, i in v._LANES.items()}[lane]
        return self.answer(frame, v.AdmittedCut(op, lane, self.key, project, ticket, binding, floor))

    def answer(self, frame, cut):
        return v.respond(frame, cut=cut, read=self.store.read,
                         compare_exchange=self.store.compare_exchange, sign=self.sign)


class ContinuityTests(unittest.TestCase):
    def setUp(self):
        self.w = Witness()
        self.addCleanup(self.w.temp.cleanup)
        self.port = v.Continuity(self.w.key, self.w.exchange)

    def test_process_interruption(self):
        self.port.reserve(*SCOPE)
        reopened = v.Continuity(self.w.key, self.w.exchange)
        with self.assertRaises(ValueError):
            reopened.inspect(*SCOPE, C)
        with self.assertRaises(ValueError):
            reopened.reserve(*SCOPE)
        with self.assertRaises(ValueError):
            reopened.reserve(P, T, E, 2)

    def test_single_restore_and_wrong_floor(self):
        token = self.port.reserve(*SCOPE)
        with self.assertRaises(ValueError):
            self.port.commit(*SCOPE, E, C)
        self.assertTrue(self.port.commit(*SCOPE, token, C))
        with self.assertRaises(ValueError):
            self.port.inspect(*SCOPE, E)
        with self.assertRaises(ValueError):
            self.port.inspect(P, T, B, 2, C)
        with self.assertRaises(ValueError):
            self.port.commit(*SCOPE, token, C)
        self.assertIs(self.port.inspect(*SCOPE, C), True)

    def test_local_dual_roll_back_remote_survives(self):
        token = self.port.reserve(*SCOPE)
        self.port.commit(*SCOPE, token, C)
        clean = v.Continuity(self.w.key, self.w.exchange)
        with self.assertRaises(ValueError):
            clean.reserve(*SCOPE)
        with self.assertRaises(ValueError):
            clean.reserve(P, T, E, 3)
        with self.assertRaises(ValueError):
            clean.inspect(P, T, E, 3, C)
        self.assertTrue(clean.inspect(*SCOPE, C))

    def test_co_restore_is_not_protection(self):
        # Negative control: restore the witness too. A new signature alone
        # does NOT prevent re-reservation. No real operation is dispatched.
        initial = self.w.path.read_bytes()
        token = self.port.reserve(*SCOPE)
        self.port.commit(*SCOPE, token, C)
        self.w.path.write_bytes(initial)
        with self.assertRaises(ValueError):
            self.port.inspect(*SCOPE, C)
        self.assertNotEqual(self.port.reserve(*SCOPE), token)

    def test_lost_reservation_and_commit_ack(self):
        def drop(frame):
            self.w.exchange(frame)
            raise TimeoutError
        lossy = v.Continuity(self.w.key, drop)
        with self.assertRaises(ValueError):
            lossy.reserve(*SCOPE)
        self.assertEqual(len(self.w.frames), 1)
        with self.assertRaises(ValueError):
            self.port.reserve(*SCOPE)
        fresh = (P, E, B, 1)
        token = self.port.reserve(*fresh)
        with self.assertRaises(ValueError):
            lossy.commit(*fresh, token, C)
        self.assertTrue(self.port.inspect(*fresh, C))

    def test_wrong_cut_reader_cannot_reserve(self):
        denied = v.AdmittedCut(b"I", "FILE", self.w.key, *SCOPE)
        for wrong in [denied, replace(denied, operation=b"R", lane="Q04"),
                      replace(denied, operation=b"R", floor=2),
                      replace(denied, operation=b"R", project=E)]:
            with self.assertRaises(ValueError):
                v.Continuity(self.w.key, lambda frame: self.w.answer(frame, wrong)).reserve(*SCOPE)
        self.assertTrue(self.port.reserve(*SCOPE))

    def test_challenge_key_signature_and_time(self):
        token = self.port.reserve(*SCOPE)
        self.port.commit(*SCOPE, token, C)
        saved = []
        def copy(frame):
            saved.append(self.w.exchange(frame))
            return saved[0]
        v.Continuity(self.w.key, copy).inspect(*SCOPE, C)
        replay = v.Continuity(self.w.key, lambda _: saved[0])
        with self.assertRaises(ValueError):
            replay.inspect(*SCOPE, C)
        with self.assertRaises(ValueError):
            v.Continuity(self.w.key, lambda req: self.w.exchange(req)[:32] + bytes(64)).inspect(*SCOPE, C)
        with self.assertRaises(ValueError):
            v.Continuity(self.w.key[::-1], self.w.exchange).inspect(*SCOPE, C)
        with patch.object(v, "monotonic_ns", side_effect=[1, 5_000_000_002]):
            with self.assertRaises(ValueError):
                self.port.inspect(*SCOPE, C)

    def test_pin_missing_store_and_fork(self):
        with self.assertRaises(ValueError):
            self.port.reserve(P, T, B, True)
        self.assertFalse(self.w.frames)
        self.w.store = v.WitnessStore(self.w.path, C)
        with self.assertRaises(ValueError):
            self.port.reserve(*SCOPE)
        self.w.store = v.WitnessStore(self.w.path.with_name("absent.db"), E)
        with self.assertRaises(ValueError):
            self.port.reserve(*SCOPE)
        self.assertFalse(self.w.store.path.exists())
        self.w.store = v.WitnessStore(self.w.path, E)
        with closing(sqlite3.connect(self.w.path)) as db:
            db.execute("CREATE TRIGGER drift AFTER INSERT ON witness BEGIN "
                       "DELETE FROM witness WHERE ticket=NEW.ticket; END")
            with self.assertRaises(ValueError):
                self.port.reserve(*SCOPE)
            self.assertEqual(db.execute("SELECT count(*) FROM witness").fetchone(), (0,))
            db.execute("DROP TRIGGER drift")
        from concurrent.futures import ThreadPoolExecutor
        def contend(unused):
            try:
                return self.port.reserve(*SCOPE)
            except ValueError:
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            winners = [x for x in pool.map(contend, range(2)) if x is not None]
        self.assertEqual(len(winners), 1)
        self.assertTrue(self.port.commit(*SCOPE, winners[0], C))


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ContinuityTests)
    result = unittest.TestResult()
    suite.run(result)
    if not result.wasSuccessful() or result.skipped or result.testsRun != 8:
        for test, problem in result.errors + result.failures:
            print(test, problem, file=sys.stderr)
        raise SystemExit(1)
    print(json.dumps(dict(suite="continuity-r26", ok=True, tests=result.testsRun,
                          synthetic=True, process_cut="RESERVED_NO_RETRY",
                          single_restore="HOLD", dual_restore="HOLD_IF_WITNESS_SURVIVES",
                          host_restore="UNPROVEN_REQUIRES_EXTERNAL_ANCHOR",
                          qualified=False, accepted=False), sort_keys=True))
