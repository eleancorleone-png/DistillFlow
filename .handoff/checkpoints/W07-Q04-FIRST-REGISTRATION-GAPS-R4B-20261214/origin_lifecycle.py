"""One-shot read-only supervision for the R9 delayed synthetic origin join.

The protected host, not a document, chooses four dedicated Store objects,
detached *current* configuration head, keys, clock and challenge provider.
AEM holds one before configuration and one separately pinned successor.
Neither is a trust root. No signer, fallback to static pairs, provisioning,
registration, dispatch or retry. Requires R8's trusted-directory assumption.
"""
from contextlib import ExitStack
from dataclasses import dataclass, replace
from hashlib import sha256
import json
import multiprocessing as mp
import re
from threading import Lock
from typing import Protocol

import signed_origins as r9
from signed_origins import r8, p, canonical, _require
from storage import Store

SCHEMA = "DF6/W07/Q04/synthetic-origin-config/v1"
held = r8.prior._hold


@dataclass(frozen=True, slots=True, repr=False)
class Head:
    device: int
    inode: int
    identity: str
    generation: int
    head: str
    digest: str


@dataclass(frozen=True, slots=True, repr=False)
class Publication:
    """Host-retained binding, never deserialized from a producer reply.

    Borrow the exact local spawn child and pre-publication cut + head.
    The host owns launch, cancellation and close. A process exit does not
    prove a commit, an attempt outcome, a trust role or authorization.
    """
    child: object
    cut: r8.join.Cut
    first: Head


class Current(Protocol):
    """Host's independently retained latest pin, outside the restore domain."""
    def read(self) -> Head: ...


def _pin(store, head, generation):
    _require(type(store) is Store and type(head) is Head and p.pin(head.digest)
             and type(head.generation) is int and head.generation == generation
             and type(head.identity) is str and re.fullmatch("[0-9a-f]{32}", head.identity))
    a = r8.Archive(store, head.device, head.inode, head.identity, generation, head.head)
    r8._identity(a)
    return a


class _Later:
    def __init__(self, owner, index):
        self.owner, self.index = owner, index

    def read(self):
        return self.owner.final[self.index]


class _Session:
    """R9 FreshChallenge and Clock. Neither controls the external producers."""
    def __init__(self, config, latest, channels, trust, clock, clock_id, current, window):
        self.config, self.latest, self.channels = config, latest, channels
        self.trust, self.clock, self.clock_id = trust, clock, clock_id
        self.current, self.window = current, window
        self.lower, self.upper = window
        self.last = self.lower
        self.first = self.second = None

    def sample(self):
        value = self.clock.sample()
        _require(type(value) is tuple and len(value) == 2 and value[0] == self.clock_id
                 and type(value[1]) is int and self.lower <= value[1] < self.upper
                 and value[1] >= self.last)
        self.last = value[1]
        return value

    def load(self, pin, challenge):
        old = self.first
        generation = 1 if old is None else 2
        archive = _pin(self.config, pin, generation)
        if old is not None:
            _require((old.device,old.inode,old.identity) == (pin.device,pin.inode,pin.identity)
                     and pin.digest != old.digest)
        inventory = {pin.digest} if old is None else {old.digest,pin.digest}
        with r8._snapshot(archive, inventory, p.SIZE) as rows:
            raw = rows[pin.digest]
        return self.decode(archive, raw, challenge)

    def decode(self, archive, raw, challenge):
        old, generation = self.first, archive.generation
        cfg = json.loads(raw.decode("ascii"), object_pairs_hook=p.duplicate_free)
        _require(canonical(cfg) == raw and p.exact(cfg, (
            "schema","phase","cut","challenge","prior","clock","not_before","expires","sources")))
        cut = self.current
        _require(cfg["schema"] == SCHEMA and cfg["clock"] == self.clock_id
                 and cfg["phase"] == ("before" if old is None else "confirm")
                 and cfg["prior"] == (None if old is None else old.digest)
                 and cfg["challenge"] == challenge
                 and cfg["cut"] == [cut.context,cut.challenge,cut.authority_head,cut.revocation_head]
                 and p.exact(cfg["sources"],r9.ROLES))
        start, end = cfg["not_before"], cfg["expires"]
        _require(type(start) is int and type(end) is int
                 and self.window[0] <= start < end <= self.window[1]
                 and (old is None or (start,end) == (self.lower,self.upper)))
        self.lower, self.upper = start, end
        self.sample()
        pairs = []
        for role, store in zip(r9.ROLES,self.channels):
            row = cfg["sources"][role]
            _require(p.exact(row,("key_sha256","record")) and type(row["record"]) is dict
                     and row["key_sha256"] == sha256(getattr(self.trust,role)).hexdigest())
            retained = Head(**row["record"])
            pairs.append((_pin(store, retained, generation),retained.digest))
        archives = [archive] + [a for a,_ in pairs]
        _require(len({a.identity for a in archives}) == 4
                 and len({(a.device,a.inode) for a in archives}) == 4)
        return tuple(pairs)

    def open(self):
        self.sample()
        pin = self.latest.read()
        self.initial = self.load(pin, self.current.challenge)
        self.first = pin
        return tuple(r9.Origin(a,d,later=_Later(self,i)) for i,(a,d) in enumerate(self.initial))

    def _observe_head(self, expected):
        self.sample()
        pin = self.latest.read()
        _pin(self.config, pin, expected.generation)
        _require(pin == expected)
        self.sample()

    def sealed(self, first, *, allow_before=False):
        # Lost response after an external publisher appended both phases.
        # Read the already sealed pair, never ask it for another challenge.
        challenge = self.trust.confirm_challenge
        _require(p.pin(challenge) and challenge != self.current.challenge)
        before = _pin(self.config,first,1)
        self.sample()
        second = self.latest.read()
        if allow_before and type(second) is Head and second.generation == 1:
            # No second detached pin: distinguish the intact four-store
            # v1 inventory from a torn publication. No signatures, #17
            # readiness, negative history or current grant inferred here.
            _pin(self.config,second,1)
            _require(second == first)
            with ExitStack() as reads:
                rows = reads.enter_context(r8._snapshot(before,{first.digest},p.SIZE))
                self.initial = self.decode(before,rows[first.digest],self.current.challenge)
                self.first = first
                for a,digest in self.initial:
                    reads.enter_context(r8._snapshot(a,{digest},r9.LIMIT))
                self._observe_head(first)
            return tuple(r9.Origin(a,d) for a,d in self.initial)
        after = _pin(self.config,second,2)
        with r8._snapshot(after,{first.digest,second.digest},p.SIZE,
                          retained=(before,first.digest)) as rows:
            self.initial = self.decode(before,rows[first.digest],self.current.challenge)
            self.first = first
            self.final = self.decode(after,rows[second.digest],challenge)
            self.second = second
        # R9 verifies all six original signatures; close_cut also checks
        # all three retained prefixes in the final nine-store read window.
        return tuple(r9.Origin(a,d,last) for (_,d),(a,last) in zip(self.initial,self.final))

    def read(self):
        # R9 invokes this once after all three authenticated initial reads.
        _require(self.first is not None and self.second is None)
        self.sample()
        challenge = self.trust.confirm_challenge.read()
        _require(p.pin(challenge) and challenge != self.current.challenge)
        pin = self.latest.read()
        self.final = self.load(pin, challenge)
        self.second = pin
        return challenge

    def close_cut(self):
        # R9 deliberately releases each authority lock between observations.
        # Five R8 snapshots are still borrowed. Only the detached head
        # observation below is bracketed inside a common nine-store lock
        # interval. Not an atomic history, clock, or cross-store commit.
        with ExitStack() as stack:
            cfg = _pin(self.config, self.second, 2)
            before = _pin(self.config,self.first,1)
            stack.enter_context(r8._snapshot(cfg, {self.first.digest,self.second.digest}, p.SIZE,
                                             retained=(before,self.first.digest)))
            for (old,first),(archive,last) in zip(self.initial,self.final):
                stack.enter_context(r8._snapshot(archive, {first,last}, r9.LIMIT,
                                                 retained=(old,first)))
            self._observe_head(self.second)


class Supervisor:
    """Own one comparison. Never reuse this session after success or failure."""
    def __init__(self, *, config: Store, latest: Current, channels: tuple[Store,...],
                 trust: r9.Trust, clock: r9.Clock):
        self._once = Lock()
        self._fixed = (config,latest,channels,trust,clock)

    def compare(self, packet, common, descriptor, expected, *, pins, readiness,
                records, current, archive, originals):
        return self._compare(False,None,packet,common,descriptor,expected,pins,readiness,
                             records,current,archive,originals)

    def inspect_sealed(self, packet, common, descriptor, expected, *, pins, readiness,
                       records, current, archive, originals, first: Head):
        """Read-only restart diagnostic, not current health or resolution.

        The caller must independently retain the first configuration Head
        and original confirmation challenge (Trust.confirm_challenge string).
        This bounded check still requires the original valid clock window.
        No missing or unknown attempt is retried, repaired, or promoted.
        """
        return self._compare(True,first,packet,common,descriptor,expected,pins,readiness,
                             records,current,archive,originals)

    def inspect_exit(self, packet, common, descriptor, expected, *, pins, readiness,
                     records, current, archive, originals, publication: Publication):
        """Nonblocking, single-use reconciliation after a synthetic publisher.

        No PID lookup, termination, second challenge, enrollment or retry.
        A missing/active child permits no store reads. An exited child,
        including a zero exit, still needs independent retained pins.
        """
        observed = {"publisher_exit":"UNOBSERVED"}
        row = self._compare(True,None,packet,common,descriptor,expected,pins,readiness,
                            records,current,archive,originals,exit_probe=(publication,observed))
        return dict(row,**observed)

    def _compare(self, restart, first, packet, common, descriptor, expected, pins,
                 readiness, records, current, archive, originals, *, exit_probe=None):
        if not self._once.acquire(blocking=False):
            return held("HOLD_SESSION_CLOSED")
        try:
            if type(expected) is not r8.prior.Expected or type(packet) is not bytes:
                return held("HOLD_INPUT")
            reason = p.inspect(packet)["reason"]
            if expected.history_state == "UNKNOWN" or reason == "HOLD_ORIGINAL_READBACK_ONLY":
                return held("HOLD_ORIGINAL_READBACK_ONLY")
            if reason != "HOLD_SYNTHETIC_STRUCTURE_ONLY":
                return held(reason)
            config,latest,channels,trust,clock = self._fixed
            _require(type(trust) is r9.Trust and type(channels) is tuple and len(channels) == len(r9.ROLES)
                     and r8.join._valid(current)
                     and current.context == r8.join.fixture_context(packet,pins,readiness,records))
            if exit_probe is not None:
                pub, observed = exit_probe
                if (type(pub) is not Publication or not r8.join._valid(pub.cut)
                        or pub.cut != current or type(pub.first) is not Head
                        or type(pub.child) is not mp.get_context("spawn").Process):
                    return held("HOLD_PUBLISHER_UNKNOWN")
                try:
                    pub.child.join(0)
                    code = pub.child.exitcode
                except (AssertionError, ValueError, OSError, AttributeError):
                    return held("HOLD_PUBLISHER_UNKNOWN")
                if code is None:
                    observed["publisher_exit"] = "PENDING"
                    return held("HOLD_PUBLISHER_PENDING")
                if type(code) is not int:
                    return held("HOLD_PUBLISHER_UNKNOWN")
                observed["publisher_exit"] = "NORMAL" if code == 0 else "ABNORMAL"
                first = pub.first
            clock_id = dict(zip(r8.join.ready.FIELDS,readiness))["clock"]
            run = _Session(config,latest,channels,trust,clock,clock_id,current,(pins.not_before,pins.expires))
            if restart:
                origins = run.sealed(first,allow_before=exit_probe is not None)
            else:
                _require(callable(getattr(trust.confirm_challenge,"read",None)))
                origins = run.open()
                trust = replace(trust,confirm_challenge=run)
            _require(type(originals) is tuple and len(originals) == 4)
            # R9 requires the same physical objects and store identities
            # on append. Reject aliases across both groups at admission.
            stores = (archive,*(o.archive for o in originals),run.first,*(o.archive for o in origins))
            _require(len({a.identity for a in stores}) == 9
                     and len({(a.device,a.inode) for a in stores}) == 9)
            if exit_probe is not None and run.second is None:
                return held("HOLD_PUBLISHER_PREFIX_ONLY")
            with ExitStack() as reads:
                result = r9.compare(packet,common,descriptor,expected,pins=pins,readiness=readiness,
                                    records=records,current=current,archive=archive,originals=originals,
                                    trust=trust,origins=origins,
                                    clock=run,_reads=reads)
                if result["reason"] != "HOLD_SYNTHETIC_SIGNED_INPUTS_ONLY":
                    return result
                run.close_cut()
            if restart:
                return held("HOLD_SEALED_READBACK_ONLY")
            return held("HOLD_SYNTHETIC_LIFECYCLE_MATCH_ONLY")
        except Exception:
            return held("HOLD_ORIGIN_LIFECYCLE")
        finally:
            self._fixed = None
