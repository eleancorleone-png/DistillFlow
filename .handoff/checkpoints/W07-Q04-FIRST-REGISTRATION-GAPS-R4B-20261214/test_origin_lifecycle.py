"""Isolated synthetic producer and detached-head fixtures. No private key."""
from contextlib import closing
from dataclasses import asdict, replace
from hashlib import sha256
import json
import multiprocessing as mp
import os
from types import SimpleNamespace
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import test_signed_origins as kat
import origin_lifecycle as api
from storage import Store


def append(store, raw):
    digest = sha256(raw).hexdigest()
    store.put(raw,digest,len(raw))
    info = store.file.stat()
    cp = store.checkpoint()
    return api.Head(info.st_dev,info.st_ino,cp["store"],cp["generation"],cp["head"],digest)


class Host:
    """Two test-only publications. R9 known answers do not prove live freshness."""
    def __init__(self, root, *, change=None, last="confirm"):
        self.inputs = kat.previous.reopen(root, kat.previous.provision(root))
        prior = self.inputs.pop("history").start
        self.inputs.pop("authority")
        self.inputs.pop("revocation")
        clock_id = dict(zip(api.r8.join.ready.FIELDS,self.inputs["readiness"]))["clock"]
        self.clock = kat.Clock(clock_id)
        self.config = Store.create(root / "config")
        self.channels = tuple(Store.create(root / r) for r in api.r9.ROLES)
        self.raw = [kat.pair(self.inputs,prior,r,clock_id,last if r=="revocation" else "confirm")
                    for r in api.r9.ROLES]
        self.change, self.pin = change, None
        self.reads = self.challenges = 0
        self.publish(0)
        host = self
        class Delayed:
            def read(self):
                host.challenges += 1
                host.publish(1)
                return kat.CONFIRM
        self.fixed = dict(config=Store(self.config.root), latest=self,
                          channels=tuple(Store(s.root) for s in self.channels),
                          trust=replace(kat.TRUST,confirm_challenge=Delayed()),clock=self.clock)

    def publish(self, phase):
        cut = self.inputs["current"]
        entries = {}
        for role,key,store,pair in zip(api.r9.ROLES,kat.KEYS,self.channels,self.raw):
            entries[role] = dict(key_sha256=sha256(key).hexdigest(),
                                 record=asdict(append(store,pair[phase])))
        cfg = dict(schema="DF6/W07/Q04/synthetic-origin-config/v1",
                   phase="confirm" if phase else "before",
                   cut=[cut.context,cut.challenge,cut.authority_head,cut.revocation_head],
                   challenge=kat.CONFIRM if phase else cut.challenge,
                   prior=self.pin.digest if phase else None,
                   clock=self.clock.ref,not_before=2,expires=7,sources=entries)
        if self.change:
            self.change(cfg)
        self.pin = append(self.config,kat.canonical(cfg))

    def read(self):
        self.reads += 1
        return self.pin


def inspect_in_new_process(first, second, inputs, config, channels, clock_id, tx):
    """Only parent-generated test metadata, not a path or network intake."""
    class Detached:
        reads = 0
        def read(self):
            self.reads += 1
            return second

    latest = Detached()
    supervisor = api.Supervisor(config=config, latest=latest, channels=channels,
                                clock=kat.Clock(clock_id), trust=kat.TRUST)
    with tx, patch.object(Store,"put") as write, patch.object(api.r8.join.issuer,"consume") as effect, \
            patch.object(api.r9,"_verify",wraps=api.r9._verify) as checked:
        result = supervisor.inspect_sealed(**inputs,first=first)
        tx.send((result,latest.reads,checked.call_count,write.call_count,effect.call_count,
                 supervisor.compare(**inputs)))


def publish_in_child(state, mode, pipe):
    """Synthetic append-only publisher. Crash strictly after known commits."""
    with pipe:
        if not pipe.poll(25) or pipe.recv() != "publish-fixture":
            raise RuntimeError("missing fixture start")
        if mode == "prefix":
            os._exit(37)
        if mode == "partial":
            append(state.channels[0],state.raw[0][1])
            os._exit(38)
        if mode == "cancel":
            return
        Host.publish(state,1)
        if mode == "lost_head":
            os._exit(39)
        # Simulated transfer to the holder of the detached synthetic pin;
        # not a protected checkpoint authority or a completion response.
        pipe.send(state.pin)
        if mode == "lost_reply":
            os._exit(40)


class Lifecycle(unittest.TestCase):
    def sample(self, **kwargs):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve() / "隔离 %23 #"
        root.mkdir()
        return Host(root,**kwargs)

    def check(self, host, reason):
        observed_writes = []
        orig = Store._db
        def observe(store, write=False):
            if write and store not in (*host.channels,host.config):
                observed_writes.append(store)
            return orig(store,write)
        run = api.Supervisor(**host.fixed)
        with patch.object(Store,"_db",observe), patch.object(api.r8.join.issuer,"consume") as effect:
            self.assertEqual(run.compare(**host.inputs),api.held(reason))
            self.assertEqual(run.compare(**host.inputs),api.held("HOLD_SESSION_CLOSED"))
            effect.assert_not_called()
        self.assertFalse(observed_writes)

    def test_delayed_sources_close_and_release_all_leases(self):
        host = self.sample()
        with patch.object(api.r9,"_verify",wraps=api.r9._verify) as verified:
            self.check(host,"HOLD_SYNTHETIC_LIFECYCLE_MATCH_ONLY")
        self.assertEqual((host.reads,host.challenges,verified.call_count),(3,1,6))
        for store in (*host.channels, host.config,host.inputs["archive"].store,
                      *(o.archive.store for o in host.inputs["originals"])):
            with closing(sqlite3.connect(store.file,timeout=0)) as db:
                db.execute("BEGIN EXCLUSIVE")
                db.execute("ROLLBACK")

    def test_missing_store_or_static_challenge_never_recreates_or_falls_back(self):
        host = self.sample()
        host.fixed["trust"] = kat.TRUST
        self.check(host,"HOLD_ORIGIN_LIFECYCLE")
        self.assertEqual(host.reads,0)
        host = self.sample()
        path = host.channels[-1].file
        path.rename(path.with_name("offline"))
        self.check(host,"HOLD_ORIGIN_LIFECYCLE")
        self.assertFalse(path.exists())
        self.assertEqual(host.challenges,0)

    def test_expired_or_conflicting_configuration_stops_before_verification(self):
        for change in (lambda c:c.update(expires=5),lambda c:c.update(clock="e"*64),
                       lambda c:c.update(path="not-a-selector"),
                       lambda c:c["sources"].pop("history"),
                       lambda c:c["sources"]["authority"].update(key_sha256="b"*64),
                       lambda c:c["sources"]["authority"].update(record=c["sources"]["history"]["record"])):
            with self.subTest(change=change):
                host = self.sample(change=change)
                with patch.object(api.r9,"_runtime") as launched:
                    self.check(host,"HOLD_ORIGIN_LIFECYCLE")
                    launched.assert_not_called()
                self.assertEqual(host.challenges,0)

    def test_late_conflict_cannot_switch_predecessor_or_extend_window(self):
        for override in ({"prior":"c"*64},{"expires":8},{"challenge":"e"*64}):
            def change(c):
                if c["phase"] == "confirm":
                    c.update(override)
            host = self.sample(change=change)
            self.check(host,"HOLD_READ_PORT")
            self.assertEqual((host.reads,host.challenges),(2,1))

    def test_revoked_signed_source_is_not_healthy(self):
        host = self.sample(last="revoked")
        self.check(host,"HOLD_READ_PORT")
        self.assertEqual((host.reads,host.challenges),(2,1))

    def test_final_lease_revoked_or_clock_expired(self):
        for mode in ("missing","conflict","expired"):
            host = self.sample()
            original = host.read
            def latest():
                pin = original()
                if host.reads == 3:
                    if mode == "missing":
                        return None
                    if mode == "conflict":
                        return replace(pin,digest="c"*64)
                    host.clock.sample = lambda:(host.clock.ref,7)
                return pin
            host.read = latest
            self.check(host,"HOLD_ORIGIN_LIFECYCLE")
            self.assertEqual(host.reads,3)

    def test_authority_advanced_after_its_confirmation(self):
        host = self.sample()
        original = host.clock.sample
        changes = []
        def sample():
            value = original()
            # At the last history reading R9 has released the authority lock.
            if host.reads == 2 and len(host.clock.samples) == 10:
                changes.append(append(host.channels[1],b"synthetic-new-generation"))
            return value
        host.clock.sample = sample
        self.check(host,"HOLD_ORIGIN_LIFECYCLE")
        self.assertEqual([p.generation for p in changes],[3])

    def test_nine_distinct_reads_overlap_at_detached_head_and_unwind(self):
        # Each private fixture contender gets its own SQLite connection.
        # An unrelated I/O error is not BUSY; no rows are modified.
        for abort in (False,True):
            host = self.sample()
            stores = (host.inputs["archive"].store,
                      *(o.archive.store for o in host.inputs["originals"]),
                      host.config,*host.channels)
            self.assertEqual(len({s.file for s in stores}),9)

            def busy():
                outcomes = []
                for store in stores:
                    with closing(sqlite3.connect(store.file,timeout=0)) as db:
                        try:
                            db.execute("BEGIN EXCLUSIVE")
                        except sqlite3.OperationalError as exc:
                            if (getattr(exc,"sqlite_errorcode",None) != getattr(sqlite3,"SQLITE_BUSY",5)
                                    and str(exc) != "database is locked"):
                                raise
                            outcomes.append(True)
                        else:
                            db.execute("ROLLBACK")
                            outcomes.append(False)
                return outcomes

            current = host.read
            states = []
            def latest():
                pin = current()
                if host.reads == 3:
                    states.append(busy())
                    if abort:
                        raise OSError("synthetic detached source unavailable")
                return pin
            host.read = latest
            self.check(host,"HOLD_ORIGIN_LIFECYCLE" if abort else "HOLD_SYNTHETIC_LIFECYCLE_MATCH_ONLY")
            self.assertEqual(states,[[True]*9])
            self.assertEqual(busy(),[False]*9)

    def test_clock_expires_before_joint_observation(self):
        host = self.sample()
        original = host.clock.sample
        def sample():
            ref, now = original()
            # R9 completes at the tenth sample. No external current read
            # after the bound closes, even when all static pins match.
            return ref, 7 if len(host.clock.samples) > 10 else now
        host.clock.sample = sample
        self.check(host,"HOLD_ORIGIN_LIFECYCLE")
        self.assertEqual(host.reads,2)

    def test_cross_group_store_alias_is_not_an_independent_observation(self):
        for mode in ("identity","physical"):
            host = self.sample()
            delta = ({"identity":host.pin.identity} if mode == "identity" else
                     {"device":host.pin.device,"inode":host.pin.inode})
            host.inputs["archive"] = replace(host.inputs["archive"],**delta)
            self.check(host,"HOLD_ORIGIN_LIFECYCLE")
            self.assertEqual((host.reads,host.challenges),(1,0))

    def test_lost_final_reply_sealed_restart_in_another_process_not_live(self):
        host = self.sample()
        first = host.pin
        delayed = host.fixed["trust"].confirm_challenge
        publish = delayed.read
        def lost():
            publish()
            raise OSError("synthetic reply lost after all durable appends")
        delayed.read = lost
        self.check(host,"HOLD_READ_PORT")
        self.assertEqual((host.challenges,host.pin.generation),(1,2))
        root = host.config.root.parent
        def snapshot():
            return {path:sha256(path.read_bytes()).digest() for path in root.rglob("*") if path.is_file()}
        before = snapshot()
        # A new regular supervisor must never fall back to a sealed pair.
        self.check(host,"HOLD_ORIGIN_LIFECYCLE")
        self.assertEqual(host.challenges,1)
        ctx = mp.get_context("spawn")
        rx,tx = ctx.Pipe(False)
        child = ctx.Process(target=inspect_in_new_process,
                            args=(first,host.pin,host.inputs,host.fixed["config"],
                                  host.fixed["channels"],host.clock.ref,tx))
        child.start()
        tx.close()
        try:
            self.assertTrue(rx.poll(30))
            self.assertEqual(rx.recv(),(api.held("HOLD_SEALED_READBACK_ONLY"),2,6,0,0,
                                        api.held("HOLD_SESSION_CLOSED")))
            child.join(20)
            self.assertEqual(child.exitcode,0)
        finally:
            rx.close()
            if child.is_alive():
                child.kill()
                child.join(5)
            child.close()
        self.assertEqual(snapshot(),before)

    def test_no_new_challenge_or_repair_of_partial_publication(self):
        host = self.sample()
        first = host.pin
        append(host.channels[0],host.raw[0][1])
        for trust in (host.fixed["trust"],kat.TRUST):
            check = api.Supervisor(**dict(host.fixed,trust=trust))
            with patch.object(Store,"put") as write:
                self.assertEqual(check.inspect_sealed(**host.inputs,first=first),
                                 api.held("HOLD_ORIGIN_LIFECYCLE"))
                write.assert_not_called()
        self.assertEqual(host.challenges,0)

    def test_prefix_mismatch_or_different_retained_challenge_is_held(self):
        host = self.sample()
        first = host.pin
        host.publish(1)
        for pin,trust in ((replace(first,head="d"*64),kat.TRUST),
                          (None,kat.TRUST),
                          (first,replace(kat.TRUST,confirm_challenge="e"*64))):
            check = api.Supervisor(**dict(host.fixed,trust=trust))
            with patch.object(api.r9,"_runtime") as launched:
                self.assertEqual(check.inspect_sealed(**host.inputs,first=pin),
                                 api.held("HOLD_ORIGIN_LIFECYCLE"))
                launched.assert_not_called()

        host.clock.sample = lambda:(host.clock.ref,7)  # original configuration expired
        check = api.Supervisor(**dict(host.fixed,trust=kat.TRUST))
        with patch.object(api.r9,"_runtime") as launched:
            self.assertEqual(check.inspect_sealed(**host.inputs,first=first),
                             api.held("HOLD_ORIGIN_LIFECYCLE"))
            launched.assert_not_called()

    def test_intact_signatures_do_not_override_wrong_archive_prefix(self):
        def conflict(c):
            if c["phase"] == "before":
                c["sources"]["authority"]["record"]["head"] = "e"*64
        host = self.sample(change=conflict)
        first = host.pin
        host.publish(1)
        check = api.Supervisor(**dict(host.fixed,trust=kat.TRUST))
        with patch.object(api.r9,"_verify",wraps=api.r9._verify) as verified:
            self.assertEqual(check.inspect_sealed(**host.inputs,first=first),
                             api.held("HOLD_ORIGIN_LIFECYCLE"))
            self.assertEqual(verified.call_count,6)
        self.assertEqual(host.reads,1)

    def test_no_promotion_after_revocation_or_unresolved_history(self):
        host = self.sample(last="revoked")
        first = host.pin
        host.publish(1)
        def inspect():
            check = api.Supervisor(**dict(host.fixed,trust=kat.TRUST))
            return check.inspect_sealed(**host.inputs,first=first)
        self.assertEqual(inspect(),api.held("HOLD_READ_PORT"))
        host.inputs["expected"] = replace(host.inputs["expected"],history_state="UNKNOWN")
        with patch.object(Store,"_db") as db:
            self.assertEqual(inspect(),api.held("HOLD_ORIGINAL_READBACK_ONLY"))
            db.assert_not_called()
        self.assertEqual((host.reads,host.challenges),(1,0))

    def _publication(self, host, mode):
        ctx = mp.get_context("spawn")
        state = SimpleNamespace(inputs={"current":host.inputs["current"]},pin=host.pin,
                                config=host.config,channels=host.channels,raw=host.raw,
                                change=None,clock=kat.Clock(host.clock.ref))
        parent,child = ctx.Pipe()
        worker = ctx.Process(target=publish_in_child,args=(state,mode,child))
        pub = api.Publication(worker,host.inputs["current"],host.pin)
        def cleanup():
            parent.close()
            child.close()
            if worker.is_alive():
                worker.kill()
                worker.join(5)
            worker.close()
        self.addCleanup(cleanup)
        worker.start()
        child.close()
        with patch.object(Store,"_db") as db:
            self._exit_check(host,pub,"PENDING","HOLD_PUBLISHER_PENDING")
            db.assert_not_called()
        parent.send("publish-fixture")
        if mode in ("complete","lost_reply"):
            self.assertTrue(parent.poll(25))
            host.pin = parent.recv()
        worker.join(25)
        self.assertEqual(worker.exitcode,{"prefix":37,"partial":38,"lost_head":39,
                                         "lost_reply":40,"cancel":0,"complete":0}[mode])
        return pub

    def _exit_check(self, host, pub, observed, reason, signatures=0):
        root = host.config.root.parent
        def snapshot():
            return {p:sha256(p.read_bytes()).digest() for p in root.rglob("*") if p.is_file()}
        before = snapshot()
        check = api.Supervisor(**dict(host.fixed,trust=kat.TRUST))
        with patch.object(Store,"put") as write, patch.object(api.r8.join.issuer,"consume") as effect, \
                patch.object(api.r9,"_verify",wraps=api.r9._verify) as verified:
            row = check.inspect_exit(**host.inputs,publication=pub)
            self.assertEqual(row,dict(api.held(reason),publisher_exit=observed))
            self.assertEqual(check.compare(**host.inputs),api.held("HOLD_SESSION_CLOSED"))
            self.assertEqual(verified.call_count,signatures)
            write.assert_not_called()
            effect.assert_not_called()
        self.assertEqual(snapshot(),before)
        self.assertEqual(host.challenges,0)

    def test_process_exit_does_not_select_or_grant_a_sealed_result(self):
        for mode,exit_state in (("complete","NORMAL"),("lost_reply","ABNORMAL")):
            with self.subTest(mode=mode):
                host = self.sample()
                pub = self._publication(host,mode)
                self._exit_check(host,pub,exit_state,"HOLD_SEALED_READBACK_ONLY",6)
                self.assertEqual(host.reads,2)

    def test_clean_cancel_and_crash_leave_before_inventory_only(self):
        for mode,exit_state in (("cancel","NORMAL"),("prefix","ABNORMAL")):
            with self.subTest(mode=mode):
                host = self.sample()
                pub = self._publication(host,mode)
                self._exit_check(host,pub,exit_state,"HOLD_PUBLISHER_PREFIX_ONLY")
                self.assertEqual(host.reads,2)
                # No reuse of a detached head that changes during recovery.
                original = host.read
                def changed():
                    pin = original()
                    return replace(pin,digest="d"*64) if host.reads == 4 else pin
                host.read = changed
                self._exit_check(host,pub,exit_state,"HOLD_ORIGIN_LIFECYCLE")
                self.assertEqual(host.reads,4)

    def test_abrupt_partial_or_unpinned_seal_cannot_be_repaired(self):
        for mode in ("partial","lost_head"):
            with self.subTest(mode=mode):
                host = self.sample()
                pub = self._publication(host,mode)
                self._exit_check(host,pub,"ABNORMAL","HOLD_ORIGIN_LIFECYCLE")
                self.assertEqual(host.reads,1)
                self.assertEqual(host.config.checkpoint()["generation"],1 if mode=="partial" else 2)
                self.assertEqual([s.checkpoint()["generation"] for s in host.channels],
                                 [2,1,1] if mode=="partial" else [2,2,2])

    def test_unknown_history_unstarted_child_or_foreign_cut_no_store_access(self):
        host = self.sample()
        child = mp.get_context("spawn").Process()
        self.addCleanup(child.close)
        pub = api.Publication(child,host.inputs["current"],host.pin)
        with patch.object(Store,"_db") as db:
            for wrong in (pub, replace(pub,child=1),replace(pub,cut=replace(pub.cut,challenge="e"*64))):
                self._exit_check(host,wrong,"UNOBSERVED","HOLD_PUBLISHER_UNKNOWN")
            host.inputs["expected"] = replace(host.inputs["expected"],history_state="UNKNOWN")
            self._exit_check(host,pub,"UNOBSERVED","HOLD_ORIGINAL_READBACK_ONLY")
            db.assert_not_called()
        self.assertEqual(host.reads,0)

    def test_unknown_never_starts_host(self):
        host = self.sample()
        host.inputs["expected"] = replace(host.inputs["expected"],history_state="UNKNOWN")
        self.check(host,"HOLD_ORIGINAL_READBACK_ONLY")
        self.assertEqual((host.reads,host.challenges,host.clock.samples),(0,0,[]))


def run_once():
    """Exercise the isolated positive join only, never the rejection suite."""
    with tempfile.TemporaryDirectory() as tmp:
        host = Host(Path(tmp).resolve())
        row = api.Supervisor(**host.fixed).compare(**host.inputs)
        matched = (row == api.held("HOLD_SYNTHETIC_LIFECYCLE_MATCH_ONLY")
                   and host.reads == 3 and host.challenges == 1)
        report = {k:row[k] for k in ("decision","reason","history","registered","accepted","retry")}
        report.update(scope="synthetic_only",passed=int(matched),
                      ed25519_verified=matched,lifecycle_verified=matched)
    print(json.dumps(report))
    return 0 if matched else 1


if __name__ == "__main__":
    if sys.argv[1:] == ["--run-once"]:
        raise SystemExit(run_once())
    result = unittest.main(exit=False).result
    if not result.wasSuccessful() or not result.testsRun or result.skipped or result.expectedFailures:
        raise SystemExit(1)
    print(json.dumps(dict(passed=result.testsRun,scope="synthetic_only",history="UNKNOWN",
                          decision="HOLD",registered=False,accepted=False,retry=False,
                          ed25519_verified=True,lifecycle_verified=True)))
