"""Q04 personal: verify one already acquired original with R1, no file discovery.

verify(expected, observed, raw) is the normal entry. expected is independently
pinned by the trusted host for the NEW attempt; observed comes from its trusted
held-object reader, never the receipt body. Keep the full binding and this
record's dependencies in the private registry. Never infer grant, role identity,
freshness, cleanup, custody or Candidate qualification from byte equality.

Optional POSIX local adapter only. A trusted dispatcher must provide a current
out-of-band approval for one dedicated existing Store per logical record
(task, attempt, stage). Keep that mapping immutable across restarts, enforce
one writer, stable private paths, no rollback/replacement and persist intent
BEFORE archive_once. This library neither issues authority nor persists intent.
After uncertainty use reconcile only, never issue another write. No Windows
sink: R1 permission checks do not establish NTFS protection. Only the explicit
self-test constructs stores, isolated and synthetic. No live Q04 work here.
"""
from dataclasses import dataclass, field
import os
import re
import sqlite3
from threading import Lock

import locate
import registry
from storage import Hold, Store

# B1 names only; W.arm and W.cleanup are separate dependencies, NOT R3 events.
# These labels enumerate valid types; they do not authenticate OS identities.
_ROLES = {
    "registrar.enroll": "registrar", "I.grant": "issuer", "K.ready": "custodian",
    "W.arm": "observer", "I.consume": "issuer", "E.effect": "executor",
    "E.terminal": "executor", "K.seal": "custodian", "W.observe": "observer",
    "W.cleanup": "observer", "authority.tip": "authority",
}
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:~-]{0,159}\Z")
_LOCK = Lock()


@dataclass(frozen=True, repr=False)
class Binding:
    task: str
    attempt: str
    stage: str
    role: str
    source: str
    sha256: str
    size: int
    kind: str
    access: str


@dataclass(frozen=True, repr=False)
class PrivateSlot:
    """Trusted, scoped approval input. Do not construct from submitted metadata."""
    binding: Binding
    sink: locate.StoreSink
    approved_path: str      # independently registered resolved private.sqlite
    approved_store_id: str
    write_approved: bool
    _spent: Lock = field(default_factory=Lock, init=False, compare=False)


def _result(status, *, readback=False):
    return dict(status=status, private_readback=readback, qualification=False,
                provenance_verified=False, task_closed=False, retry=False)


def _valid(x):
    return (type(x) is Binding and all(type(v) is str and _ID.fullmatch(v)
            for v in (x.task, x.attempt, x.stage, x.role, x.source, x.kind, x.access))
            and _ROLES.get(x.stage) == x.role and x.kind == "original"
            and x.access == "private" and type(x.size) is int and 0 < x.size <= 8*1024*1024
            and registry.sha(x.sha256))


def _check(expected, observed, raw):
    if (not _valid(expected) or not _valid(observed) or expected != observed
            or type(raw) is not bytes):
        raise Hold("Q04_BINDING")
    pin = locate.Pin("DistillFlow", expected.task, expected.attempt,
                     expected.sha256, expected.size, "private")
    candidate = locate.Candidate(observed.source, pin, observed.kind, raw)
    check = locate.recover(pin, [candidate], {expected.source}, sink=None)
    if (check["status"] != "exists_unstaged" or check["scope_complete"] is not True
            or check["findings"] != ["exact"]):
        raise Hold("Q04_BYTES")
    return pin


def verify(expected, observed, raw):
    """Pure byte check; no Store, no persistence, no launch."""
    try:
        _check(expected, observed, raw)
    except Hold:
        return _result("hold_original")
    return _result("exact_unstaged")


def _slot(slot, expected):
    if (os.name != "posix" or type(slot) is not PrivateSlot or
            not _valid(slot.binding) or slot.binding != expected or
            type(slot.sink) is not locate.StoreSink or
            type(slot.sink.visibility) is not str or slot.sink.visibility != "private" or
            type(slot.sink.store) is not Store or slot.sink.store._allow or
            type(slot.approved_path) is not str or type(slot.approved_store_id) is not str):
        raise Hold("Q04_PRIVATE_SLOT")
    store = slot.sink.store
    if str(store.file.resolve(strict=True)) != slot.approved_path:
        raise Hold("Q04_TARGET")
    state = store.checkpoint()
    if state["store"] != slot.approved_store_id or state["generation"] not in (0, 1):
        raise Hold("Q04_SLOT_CONFLICT")
    return state["generation"]


def _transfer(slot, expected, observed, raw, write):
    try:
        pin = _check(expected, observed, raw)
        with _LOCK:
            occupied = _slot(slot, expected)
            if write and slot.write_approved is not True:
                raise Hold("Q04_NO_APPROVAL")
            if not occupied:
                if not write or not slot._spent.acquire(blocking=False):
                    return _result("hold_verify_only")
                # No retries, including ambiguous SQLite commit and readback errors.
                slot.sink.create_once(pin, raw)
            if (_slot(slot, expected) != 1 or slot.sink.read(pin) != raw):
                raise Hold("Q04_READBACK")
            return _result("private_bytes_verified", readback=True)
    except (Hold, OSError, RuntimeError, ValueError, TypeError, sqlite3.Error):
        return _result("hold_verify_only")


def archive_once(slot, expected, observed, raw):
    return _transfer(slot, expected, observed, raw, True)


def reconcile(slot, expected, observed, raw):
    return _transfer(slot, expected, observed, raw, False)


if __name__ == "__main__":
    import sys
    if sys.argv[1:] != ["--self-test"] or os.name != "posix":
        raise SystemExit(2)
    from dataclasses import replace
    from pathlib import Path
    from tempfile import TemporaryDirectory
    import unittest
    from unittest.mock import patch

    class Offline(unittest.TestCase):
        def setUp(self):
            tmp = TemporaryDirectory()
            self.addCleanup(tmp.cleanup)
            self.raw = b"synthetic-only\x00\xff\r\n"
            self.p = Binding("test", "attempt-A", "I.consume", "issuer", "synthetic-I",
                             registry.digest(self.raw), len(self.raw), "original", "private")
            self.o = replace(self.p)
            self.s = Store.create(Path(tmp.name) / "private")
            self.slot = PrivateSlot(self.p, locate.StoreSink(self.s),
                                    str(self.s.file.resolve()), self.s.checkpoint()["store"], True)

        def archive(self, slot):
            return archive_once(slot, self.p, self.o, self.raw)

        def test_default(self):
            r = verify(self.p, self.o, self.raw)
            self.assertEqual(r["status"], "exact_unstaged")
            self.assertFalse(r["private_readback"] or r["qualification"])
            self.assertEqual(self.s.checkpoint()["generation"], 0)

        def test_pins(self):
            for delta in (dict(sha256="0"*64), dict(size=True), dict(size=1)):
                bad = replace(self.p, **delta)
                self.assertEqual(verify(bad, replace(bad), self.raw)["status"], "hold_original")

        def test_misbound(self):
            for delta in (dict(attempt="attempt-B"), dict(source="untrusted"),
                          dict(task="misc"), dict(role="executor"), dict(stage="I.grant")):
                self.assertEqual(verify(self.p, replace(self.o, **delta),
                                        self.raw)["status"], "hold_original")

        def test_bad_class(self):
            for delta in (dict(kind="derived"), dict(access="public"), dict(role="observer")):
                bad = replace(self.p, **delta)
                self.assertEqual(verify(bad, replace(bad), self.raw)["status"], "hold_original")

        def test_stage_roles(self):
            for stage, role in _ROLES.items():
                x = replace(self.p, stage=stage, role=role)
                self.assertEqual(verify(x, replace(x), self.raw)["status"], "exact_unstaged")

        def test_refuse_before_write(self):
            for slot in (None, replace(self.slot, write_approved=False),
                         replace(self.slot, write_approved=1),
                         replace(self.slot, binding=replace(self.p, attempt="other")),
                         replace(self.slot, approved_store_id="bad"),
                         replace(self.slot, approved_path="bad"),
                         replace(self.slot, sink=locate.StoreSink(self.s, "public"))):
                self.assertEqual(self.archive(slot)["status"], "hold_verify_only")
            self.assertEqual(self.s.checkpoint()["generation"], 0)

        def test_idempotence_and_conflict(self):
            one = self.archive(self.slot)
            self.assertTrue(one["private_readback"])
            self.assertFalse(one["qualification"] or one["task_closed"])
            self.assertNotIn(self.slot.approved_path, repr(one))
            self.assertNotIn("synthetic", repr(one))
            self.assertEqual(self.archive(self.slot), one)
            changed = self.raw + b"x"
            p = replace(self.p, size=len(changed), sha256=registry.digest(changed))
            self.assertFalse(archive_once(replace(self.slot, binding=p), p, replace(p),
                                         changed)["private_readback"])
            self.assertEqual(self.s.checkpoint()["generation"], 1)
            self.assertEqual(self.s.read_bytes(self.p.sha256, self.p.size), self.raw)

        def test_unknown_before_commit(self):
            with patch.object(self.slot.sink, "create_once", side_effect=OSError()) as put:
                for _ in range(2):
                    self.assertEqual(self.archive(self.slot)["status"], "hold_verify_only")
                put.assert_called_once()
            self.assertFalse(reconcile(self.slot, self.p, self.o, self.raw)["private_readback"])
            self.assertEqual(self.s.checkpoint()["generation"], 0)

        def test_lost_response(self):
            put = self.slot.sink.create_once
            def lost(*args):
                put(*args)
                raise OSError()
            with patch.object(self.slot.sink, "create_once", side_effect=lost) as write:
                self.assertEqual(self.archive(self.slot)["status"], "hold_verify_only")
                r = reconcile(self.slot, self.p, self.o, self.raw)
                write.assert_called_once()
            self.assertTrue(r["private_readback"])
            self.assertFalse(r["retry"] or r["qualification"])

    unittest.main(argv=[sys.argv[0]], verbosity=2)
