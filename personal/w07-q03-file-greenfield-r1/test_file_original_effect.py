"""Synthetic original only. Never enrolls a role, runs ETW or reads an ETL."""
from contextlib import closing
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from file_authority_order import Authority
from file_original_effect import OriginalReadPin, _read_bound, read_original_once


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
    orig = fixture_pin(d["vol"], bytes.fromhex(d["id"]), d["size"], bytes.fromhex(d["sha"]))
    if os.name == "nt":
        import msvcrt
        fd = msvcrt.open_osfhandle(d["reader"], os.O_RDONLY | os.O_BINARY)
    else:
        fd = d["reader"]
    try:
        result = effect(a, orig, fd)
        offset = os.lseek(fd, 0, os.SEEK_CUR)
    finally:
        os.close(fd)
    print(json.dumps([result, offset]))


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

    def test_separate_process_read_retains_producer_cursor(self):
        os.lseek(self.fd, 5, os.SEEK_SET)
        with self.original.open("rb", buffering=0) as posix_reader:
            kwargs = {} if os.name == "nt" else {"pass_fds": (posix_reader.fileno(),)}
            with subprocess.Popen([sys.executable, "-B", __file__, "--fixture-child"],
                                  text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, **kwargs) as child:
                try:
                    if os.name == "nt":
                        import msvcrt
                        from native_original_handoff import lend_original_readonly
                        reader = lend_original_readonly(msvcrt.get_osfhandle(self.fd),
                                                        int(child._handle), identity(self.fd))
                    else:
                        reader = posix_reader.fileno()
                    msg = dict(db=str(self.db), vol=self.pin.volume, id=self.pin.file_id.hex(),
                               size=self.pin.size, sha=self.pin.digest.hex(), reader=reader)
                    out, err = child.communicate(json.dumps(msg)+"\n", timeout=15)
                finally:
                    if child.poll() is None:
                        child.kill()
                        child.wait()
                self.assertEqual(child.returncode, 0, err)
                self.assertEqual(json.loads(out), [4, self.pin.size])
        self.assertEqual(os.lseek(self.fd, 0, os.SEEK_CUR), 5)
        self.assertEqual(self.rows(), [(self.pin.binding(), self.pin.size, self.pin.digest)])


if __name__ == "__main__":
    if sys.argv[1:] == ["--fixture-child"]:
        consume_fixture_child()
    else:
        unittest.main()
