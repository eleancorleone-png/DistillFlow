"""Synthetic original only. Never enrolls a role, runs ETW or reads an ETL."""
from contextlib import closing
from dataclasses import replace
import errno
import hashlib
import ctypes
import importlib.util
from unittest.mock import MagicMock, patch
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from file_authority_order import Authority
from file_original_effect import (OriginalReadPin, _read_bound, read_original_once,
                                  _receive_once, consume_original_once)


def p(n):
    return bytes([n]) * 32


def identity(fd):
    if os.name == "nt":
        import msvcrt
        from native_original_handoff import inspect_original
        return inspect_original(msvcrt.get_osfhandle(fd))
    meta = os.fstat(fd)
    return meta.st_dev, meta.st_ino.to_bytes(16, "big")


def fixture_pin(volume, file_id, size, digest):
    return OriginalReadPin(p(10), p(11), p(12), p(13), volume, file_id, size, digest)


def effect(a, admitted, fd, *, sample=None):
    args = (a, p(2), admitted, p(5), p(6), fd)
    if os.name == "nt" and sample is None:
        return read_original_once(*args, now=lambda: 4, floor=2)
    # Only the fixture can select POSIX identity; production has no fallback.
    return _read_bound(*args, now=lambda: 4, floor=2, sample=sample or identity)


def consume_fixture_child():
    # Test-only local pipe; production must not use it for enrollment or pins.
    d = json.loads(sys.stdin.readline())
    a = Authority(d["db"], p(1))
    orig = OriginalReadPin(bytes.fromhex(d["context"]), bytes.fromhex(d["attempt"]),
                           bytes.fromhex(d["generation"]), bytes.fromhex(d["lease"]),
                           d["vol"], bytes.fromhex(d["id"]), d["size"], bytes.fromhex(d["sha"]))
    args = a, p(2), orig, p(5), p(6), d["reader"]
    # Check the receiver-local value before process teardown can hide a leak.
    # Query only; never close or reuse the numeric value after ownership transfer.
    h = d["reader"]
    if os.name == "nt":
        from ctypes import wintypes as w
        from native_original_handoff import api
        info = api("GetHandleInformation", w.BOOL, w.HANDLE, ctypes.POINTER(w.DWORD))
        flags = w.DWORD()
        if not info(h, ctypes.byref(flags)):
            raise ctypes.WinError(ctypes.get_last_error())
        result = consume_original_once(*args, now=lambda: 4, floor=2)
        ctypes.set_last_error(0)
        closed = not info(h, ctypes.byref(flags)) and ctypes.get_last_error() == 6
    else:
        os.fstat(h)
        result = _receive_once(*args, now=lambda: 4, floor=2, adopt=lambda fd: fd,
                               close_raw=None, sample=identity, close_fd=os.close)
        try:
            os.fstat(h)
        except OSError as error:
            closed = error.errno == errno.EBADF
        else:
            closed = False
    print(json.dumps({"ordinal": result, "closed_before_exit": closed}))


def deliver_fixture(case, source, original, producer_fd, db, pin, expected_ordinal):
    os.lseek(producer_fd, 5, os.SEEK_SET)
    with source.open("rb", buffering=0) as posix_reader:
        kwargs = {} if os.name == "nt" else {"pass_fds": (posix_reader.fileno(),)}
        with subprocess.Popen([sys.executable, "-B", "-E", "-s", "-S", __file__, "--fixture-child"],
                              text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, **kwargs) as child:
            try:
                if os.name == "nt":
                    import msvcrt
                    from native_original_handoff import lend_original_readonly
                    producer = producer_fd if source == original else posix_reader.fileno()
                    reader = lend_original_readonly(msvcrt.get_osfhandle(producer),
                                                    int(child._handle), identity(producer))
                else:
                    reader = posix_reader.fileno()
                msg = dict(db=str(db), vol=pin.volume, id=pin.file_id.hex(),
                           size=pin.size, sha=pin.digest.hex(), reader=reader,
                           context=pin.context.hex(), attempt=pin.attempt.hex(),
                           generation=pin.generation.hex(), lease=pin.lease.hex())
                out, err = child.communicate(json.dumps(msg)+"\n", timeout=15)
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait()
            case.assertEqual(child.returncode, 0, err)
            report = json.loads(out)
            case.assertIs(report["closed_before_exit"], True)
            case.assertEqual(report["ordinal"], expected_ordinal)
    case.assertEqual(os.lseek(producer_fd, 0, os.SEEK_CUR), 5)


class OriginalEffect(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = self.root / "local.db"
        self.a = Authority.create_new(self.db, p(1))
        self.payload = b"ordinary synthetic" * 6000
        self.original = self.root / "a.dat"
        self.original.write_bytes(self.payload)
        opened = self.original.open("rb", buffering=0)
        self.addCleanup(opened.close)
        self.fd = opened.fileno()
        self.pin = fixture_pin(*identity(self.fd), len(self.payload),
                               hashlib.sha256(self.payload).digest())
        binding = self.pin.binding()
        self.assertEqual(self.a.grant(p(2), binding, 0, 20, now=lambda: 1, floor=0), 1)
        self.assertEqual(self.a.step("borrow", p(2), binding, p(4), now=lambda: 2, floor=1), 2)

    def rows(self):
        with closing(sqlite3.connect(self.db)) as db:
            return db.execute("SELECT binding,size,sha256 FROM verified_read").fetchall()

    def test_distinct_identical_bytes_rejected_before_io_and_burned(self):
        other = self.root / "b.dat"
        other.write_bytes(self.payload)
        with other.open("rb", buffering=0) as wrong:
            self.assertNotEqual(identity(wrong.fileno()), identity(self.fd))
            self.assertIsNone(effect(self.a, self.pin, wrong.fileno()))
            self.assertEqual(wrong.tell(), 0)
        self.assertIsNone(effect(Authority(self.db, p(1)), self.pin, self.fd))
        self.assertEqual(os.lseek(self.fd, 0, os.SEEK_CUR), 0)
        self.assertEqual(self.rows(), [])

    def test_local_context_cannot_be_substituted(self):
        for field, value in (("context", p(30)), ("attempt", p(31)), ("generation", p(32)),
                             ("lease", p(33)), ("size", self.pin.size-1), ("digest", p(35)),
                             ("volume", self.pin.volume % (2**64-1)+1),
                             ("file_id", bytes([self.pin.file_id[0] ^ 1])+self.pin.file_id[1:])):
            with self.subTest(field=field):
                self.assertIsNone(effect(self.a, replace(self.pin, **{field:value}), self.fd))
        self.assertEqual(os.lseek(self.fd, 0, os.SEEK_CUR), 0)
        self.assertEqual(self.rows(), [])

    def test_invalid_binding_rejected(self):
        for field, value in (("size", True), ("size", 64*1024*1024+1),
                             ("volume", False), ("volume", 2**64), ("file_id", bytes(16)),
                             ("digest", bytearray(p(9))), ("attempt", bytes(32))):
            with self.subTest(field=field):
                self.assertIsNone(effect(self.a, replace(self.pin, **{field:value}), self.fd))
        self.assertEqual(self.rows(), [])

    def test_identity_lost_after_read_blocks_local_commit(self):
        positions = []

        def sample(fd):
            positions.append(os.lseek(fd, 0, os.SEEK_CUR))
            if len(positions) == 2:
                raise OSError("synthetic after-read identity loss")
            return identity(fd)

        self.assertIsNone(effect(self.a, self.pin, self.fd, sample=sample))
        self.assertEqual(positions, [0, len(self.payload)])
        self.assertEqual(self.rows(), [])
        os.lseek(self.fd, 0, os.SEEK_SET)
        self.assertIsNone(effect(self.a, self.pin, self.fd))
        self.assertEqual(os.lseek(self.fd, 0, os.SEEK_CUR), 0)

    def test_nonzero_cursor_rejected_without_read(self):
        os.lseek(self.fd, 7, os.SEEK_SET)
        self.assertIsNone(effect(self.a, self.pin, self.fd))
        self.assertEqual(os.lseek(self.fd, 0, os.SEEK_CUR), 7)
        self.assertEqual(self.rows(), [])

    def test_revoked_before_read(self):
        self.assertEqual(self.a.revoke(p(2), self.pin.binding(), now=lambda: 3, floor=2), 3)
        self.assertIsNone(effect(self.a, self.pin, self.fd))
        self.assertEqual(os.lseek(self.fd, 0, os.SEEK_CUR), 0)
        self.assertEqual(self.rows(), [])


    def receive_duplicate(self, close_fd, *, now=lambda:4):
        fd = os.dup(self.fd)
        return _receive_once(self.a, p(2), self.pin, p(5), p(6), fd, now=now, floor=2,
                             adopt=lambda h:h, close_raw=self.fail, sample=identity,
                             close_fd=close_fd)

    def test_owned_close_precedes_completion_clock_and_commit(self):
        events = []

        def close(fd):
            os.close(fd)
            events.append("closed")

        def clock():
            events.append("clock")
            return 4

        self.assertEqual(self.receive_duplicate(close, now=clock), 4)
        self.assertEqual(events, ["clock", "clock", "closed", "clock"])
        self.assertEqual(self.rows(), [(self.pin.binding(), self.pin.size, self.pin.digest)])

    def test_uncertain_close_preserves_intent_without_verified_read(self):
        closes = []

        def ambiguous(fd):
            os.close(fd)
            closes.append(fd)
            raise OSError("synthetic lost close response")

        with self.assertRaisesRegex(OSError, "RECEIVER_CLOSE_UNKNOWN"):
            self.receive_duplicate(ambiguous)
        self.assertEqual(len(closes), 1)
        self.assertEqual(self.rows(), [])
        self.assertEqual(os.lseek(self.fd, 0, os.SEEK_CUR), self.pin.size)
        os.lseek(self.fd, 0, os.SEEK_SET)
        self.assertIsNone(effect(Authority(self.db, p(1)), self.pin, self.fd))
        self.assertEqual(os.lseek(self.fd, 0, os.SEEK_CUR), 0)

    def test_revocation_closes_owned_descriptor_without_io(self):
        self.assertEqual(self.a.revoke(p(2), self.pin.binding(), now=lambda:3, floor=2), 3)
        close = MagicMock(side_effect=os.close)
        self.assertIsNone(self.receive_duplicate(close))
        close.assert_called_once()
        self.assertEqual(self.rows(), [])
        self.assertEqual(os.lseek(self.fd, 0, os.SEEK_CUR), 0)

    def test_adoption_failure_closes_raw_handle_only_once(self):
        for known, reason in ((1, "ADOPTION_FAILED"), (0, "ADOPTION_CLOSE_UNKNOWN")):
            with self.subTest(reason=reason):
                close = MagicMock(return_value=known)
                with self.assertRaisesRegex(OSError, reason):
                    _receive_once(self.a, p(2), self.pin, p(5), p(6), 1234,
                                  now=self.fail, floor=2, adopt=MagicMock(side_effect=OSError),
                                  close_raw=close, sample=self.fail, close_fd=self.fail)
                close.assert_called_once_with(1234)

    def test_lender_refuses_uncertain_close_after_duplication(self):
        # Isolate the actual Python lender's control flow with no Win32 calls.
        spec = importlib.util.spec_from_file_location("isolated_lender",
                Path(__file__).with_name("native_original_handoff.py"))
        module = importlib.util.module_from_spec(spec)
        with patch.object(ctypes, "WinDLL", create=True, return_value=MagicMock()):
            spec.loader.exec_module(module)
        expected = (1, bytes([7])*16)
        module.process_id = lambda h: os.getpid()+1
        module.inspect_original = lambda h: expected
        # This fixture isolates close/duplicate ordering; the real Win32
        # access-mask gate is exercised in test_readonly_loan_r22.py.
        module.inspect_receiving_readonly_original = MagicMock(return_value=expected)
        module.reopen = lambda *args: 101
        module.last_error = lambda: OSError("synthetic lender close")
        module.close_handle = MagicMock(return_value=0)

        def duplicate(source, original, target, out, rights, inherit, options):
            ctypes.cast(out, ctypes.POINTER(ctypes.c_void_p))[0] = 202
            return 1

        module.duplicate = MagicMock(side_effect=duplicate)
        with self.assertRaisesRegex(OSError, "LENDER_READER_CLOSE_UNKNOWN"):
            module.lend_original_readonly(900, 901, expected)
        module.inspect_receiving_readonly_original.assert_called_once_with(101)
        module.duplicate.assert_called_once()
        module.close_handle.assert_called_once_with(101)

    def delivery(self, source, expected_ordinal):
        deliver_fixture(self, source, self.original, self.fd, self.db, self.pin, expected_ordinal)

    def test_separate_process_read_retains_producer_cursor(self):
        self.delivery(self.original, 4)
        self.assertEqual(self.rows(), [(self.pin.binding(), self.pin.size, self.pin.digest)])

    def test_receiver_rejects_and_closes_different_same_content_object(self):
        # Delivery is real; the synthetic receiver is pinned to the first file.
        # A distinct second file with equal bytes must burn the original intent.
        other = self.root / "second.dat"
        other.write_bytes(self.payload)
        self.delivery(other, None)
        self.assertEqual(self.rows(), [])
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute("SELECT ticket,followup FROM effect_intent").fetchall(),
                             [(p(2), p(6))])


if __name__ == "__main__":
    if sys.argv[1:] == ["--fixture-child"]:
        consume_fixture_child()
    else:
        unittest.main()
