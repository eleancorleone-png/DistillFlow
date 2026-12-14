"""AEM stores in one isolated temporary test root. No real Q04 source or action."""
from contextlib import closing
from dataclasses import replace
from hashlib import sha256
import json
import multiprocessing as mp
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "W07-Q04-TRANSPORT-AND-OUTER-R2-20261214/outer-r2")]
import test_registration_readiness_join as r7
import persistent_readback as impl
from storage import Hold, Store


def provision(root, lost_ack=False):
    """Test-only writer. Return only detached fixture metadata, not payloads."""
    data = r7.fixture()
    rows = data["ports"].rows
    groups = [tuple(data["projections"].values())] + [(rows[k][1],) for k in impl.join.STAGES]
    output = []
    for n, blobs in enumerate(groups):
        store = Store.create(root / str(n))
        for raw in blobs:
            fault = "after_commit" if lost_ack and n == 1 else None
            try:
                store.put(raw, sha256(raw).hexdigest(), len(raw), fault=fault)
            except Hold as exc:
                if not fault or str(exc) != "OUTCOME_UNKNOWN_VERIFY_ONLY":
                    raise
        info = store.file.stat()
        cp = store.checkpoint()
        output.append((info.st_dev, info.st_ino, cp["store"], cp["generation"], cp["head"]))
    return output


def writer(path, tx):
    with tx:
        tx.send(provision(path, lost_ack=True))


class Source:
    def __init__(self, start, end):
        self.start, self.end, self.calls = start, end, []

    def before(self):
        self.calls.append("before")
        return self.start

    def confirm(self):
        self.calls.append("confirm")
        return self.end


def reopen(root, fixed):
    data = r7.fixture()
    rows = data.pop("ports").rows
    head = data.pop("projections")["latest_head"]
    archive, *bins = [impl.Archive(Store(root / str(i)), *pin) for i,pin in enumerate(fixed)]
    originals = tuple(impl.Original(a, rows[k][0]) for a,k in zip(bins,impl.join.STAGES))
    rev = impl.Revocation(data["current"], data["pins"].issuer.hex(), data["pins"].generation, False, 4)
    return dict(data, archive=archive, originals=originals, history=Source(head,head),
                authority=Source(rows["before"], rows["confirm"]), revocation=Source(rev,replace(rev,tick=5)))


class Persistent(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "合成 %23 #"
        self.root.mkdir()

    def sample(self):
        return reopen(self.root, provision(self.root))

    def check(self, data, reason):
        def snapshot():
            return {p:p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        initial = snapshot()
        with patch.object(Store,"put",side_effect=AssertionError) as put, \
             patch.object(impl.join.issuer,"consume",side_effect=AssertionError) as consume:
            row = impl.compare(**data)
            put.assert_not_called()
            consume.assert_not_called()
        self.assertEqual(row, impl.prior._hold(reason))
        self.assertEqual(initial, snapshot())

    def test_reopen_after_writer_exit_and_lost_ack(self):
        ctx = mp.get_context("spawn")
        rx, tx = ctx.Pipe(False)
        child = ctx.Process(target=writer, args=(self.root,tx))
        child.start()
        tx.close()
        try:
            self.assertTrue(rx.poll(20))
            fixed = rx.recv()
            child.join(20)
            self.assertEqual(child.exitcode, 0)
        finally:
            rx.close()
            if child.is_alive():
                child.kill()
                child.join(5)
            child.close()
        data = reopen(self.root, fixed)
        self.check(data,"HOLD_SYNTHETIC_PERSISTED_MATCH_ONLY")
        for key in ("history","authority","revocation"):
            self.assertEqual(data[key].calls,["before","confirm"])

    def test_unknown_history_does_not_read_or_provision(self):
        data = self.sample()
        data["expected"] = replace(data["expected"], history_state="UNKNOWN")
        with patch.object(Store,"_db") as read:
            self.check(data,"HOLD_ORIGINAL_READBACK_ONLY")
            read.assert_not_called()
        self.assertEqual(data["history"].calls,[])

    def test_history_not_inferred_from_current_or_local_checkpoint(self):
        data = self.sample()
        data["history"].start = None
        self.check(data,"HOLD_PRIOR_HEAD")
        self.assertEqual(data["authority"].calls,[])
        self.assertEqual(data["revocation"].calls,[])
        data["history"] = Source(data["history"].end,b"changed")
        self.check(data,"HOLD_PRIOR_CHANGED")

    def test_wrong_identity_checkpoint_or_missing_archive(self):
        data = self.sample()
        a = data["archive"]
        for delta in ({"inode":a.inode+1},{"generation":a.generation-1},
                      {"identity":"f"*32},{"head":"a"*64}):
            self.check(dict(data,archive=replace(a,**delta)),"HOLD_ARCHIVE_OR_SOURCE")
        a.store.file.rename(a.store.file.with_suffix(".absent"))
        self.check(data,"HOLD_ARCHIVE_OR_SOURCE")
        self.assertFalse(a.store.file.exists())
        self.assertEqual(data["authority"].calls,[])

    def test_wrong_stage_source_or_wrong_private_store_stops_before_confirmation(self):
        data = self.sample()
        first, second, *others = data["originals"]
        for bad in (replace(first,archive=second.archive),
                    replace(first,observed=replace(first.observed,source="different"))):
            self.check(dict(data,originals=(bad,second,*others)),"HOLD_READ_PORT")
        self.assertEqual(data["authority"].calls,["before","before"])

    def test_wal_refused_before_sqlite_can_create_sidecars(self):
        data = self.sample()
        with closing(sqlite3.connect(data["archive"].store.file)) as db:
            self.assertEqual(db.execute("PRAGMA journal_mode=WAL").fetchone(),("wal",))
        self.check(data,"HOLD_ARCHIVE_OR_SOURCE")
        self.assertFalse(any(self.root.rglob("*-shm")))

    def test_unknown_or_changed_revocation_cannot_become_current(self):
        data = self.sample()
        rev = data["revocation"].start
        for bad in (None,replace(rev,revoked=True),replace(rev,revoked=0),
                    replace(rev,generation=rev.generation+1),replace(rev,issuer="a"*64),
                    replace(rev,cut=replace(rev.cut,revocation_head="b"*64)),
                    replace(rev,tick=3),replace(rev,tick=8)):
            source = Source(bad,rev)
            self.check(dict(data,revocation=source),"HOLD_READ_PORT")
            self.assertEqual(source.calls,["before"])
        data["revocation"].end = replace(rev,revoked=True,tick=5)
        self.check(data,"HOLD_READ_PORT")
        self.assertNotIn("confirm",data["history"].calls)

    def test_authority_unavailable_stops_before_revocation(self):
        data = self.sample()
        data["authority"].start = replace(data["authority"].start,registration="HELD")
        self.check(data,"HOLD_READ_PORT")
        self.assertEqual(data["revocation"].calls,[])

    def test_all_five_reads_stay_locked_until_final_history_confirmation(self):
        data = self.sample()
        blocked = []
        archives = [data["archive"], *(o.archive for o in data["originals"])]
        def confirm():
            for a in archives:
                with closing(sqlite3.connect(a.store.file,timeout=0)) as db:
                    db.execute("BEGIN IMMEDIATE")
                    db.execute("INSERT INTO objects(sha,size,tier,body) VALUES(?,1,'private',?)",
                               (sha256(b"x").hexdigest(),b"x"))
                    try:
                        db.commit()
                    except sqlite3.OperationalError as exc:
                        if str(exc) != "database is locked":
                            raise
                        db.rollback()
                        blocked.append(a.identity)
            return data["history"].end
        data["history"].confirm = confirm
        self.check(data,"HOLD_SYNTHETIC_PERSISTED_MATCH_ONLY")
        self.assertEqual(len(set(blocked)),5)
        control = archives[-1].store
        self.assertTrue(control.put(b"x",sha256(b"x").hexdigest(),1)["inserted"])
        self.check(data,"HOLD_READ_PORT")


if __name__ == "__main__":
    result = unittest.main(exit=False).result
    if not result.wasSuccessful() or not result.testsRun or result.skipped or result.expectedFailures:
        raise SystemExit(1)
    print(json.dumps(dict(passed=result.testsRun, scope="synthetic_only", history="UNKNOWN",
                          decision="HOLD", registered=False, accepted=False, retry=False)))
