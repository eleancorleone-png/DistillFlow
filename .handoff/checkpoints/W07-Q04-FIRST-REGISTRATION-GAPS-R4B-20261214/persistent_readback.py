"""Read R4b history and R7 records from existing private AEM CAS stores.

Synthetic inputs only. Trusted caller supplies dedicated, quiescent stores,
separately retained identity/checkpoint pins, observed bindings, and independent
read-only history/current/revocation ports. No provisioning, recovery writes,
signing, effect, credentials, arbitrary file selectors or live authority here.
The external host must protect the directories, sources and clock. SQLite
locks and a local checkpoint prove none of those properties or freshness.
"""
from contextlib import ExitStack, contextmanager, nullcontext
from dataclasses import dataclass
from hashlib import sha256
import stat
from typing import Protocol

from admission_journal import _rollback_header
import preparation as p
import preregistration_join as prior
import registration_readiness_join as join
from storage import Store, Hold


@dataclass(frozen=True, slots=True, repr=False)
class Archive:
    store: Store
    device: int
    inode: int
    identity: str
    generation: int
    head: str


@dataclass(frozen=True, slots=True, repr=False)
class Original:
    archive: Archive
    observed: join.Binding


@dataclass(frozen=True, slots=True, repr=False)
class Revocation:
    cut: join.Cut
    issuer: str
    generation: int
    revoked: bool
    tick: int


class HistorySource(Protocol):
    """Detached canonical R4b latest_head, never read from the tested CAS."""
    def before(self) -> bytes: ...
    def confirm(self) -> bytes: ...


class AuthoritySource(Protocol):
    def before(self) -> join.Reading: ...
    def confirm(self) -> join.Reading: ...


class RevocationSource(Protocol):
    def before(self) -> Revocation: ...
    def confirm(self) -> Revocation: ...


def _identity(a):
    if (type(a) is not Archive or type(a.store) is not Store or a.store._allow
            or type(a.device) is not int or type(a.inode) is not int or a.inode <= 0
            or type(a.identity) is not str or type(a.generation) is not int or not p.pin(a.head)):
        raise Hold("archive pin")
    path = a.store.file
    st = path.lstat()
    if (path != a.store.root / "private.sqlite" or path.resolve(strict=True) != path
            or not stat.S_ISREG(st.st_mode) or st.st_nlink != 1
            or (st.st_dev, st.st_ino) != (a.device, a.inode)):
        raise Hold("archive identity")


@contextmanager
def _snapshot(a, digests, limit, *, retained=None):
    """Retain a shared rollback lock across AEM's separate read connections."""
    _identity(a)
    if (a.generation != len(digests) or not all(map(p.pin, digests))
            or not _rollback_header(a.store.file)):
        raise Hold("archive format")
    with a.store._db() as db:
        db.execute("BEGIN")
        if db.execute("PRAGMA journal_mode").fetchone() != ("delete",):
            raise Hold("journal")
        rows = db.execute("SELECT sha,size,tier FROM objects LIMIT ?", (len(digests)+1,)).fetchall()
        if (len(rows) != len(digests) or {x[0] for x in rows} != digests
                or any(type(n) is not int or not 0 < n <= limit or tier != "private"
                       for _, n, tier in rows)):
            raise Hold("inventory")
        _identity(a)
        prefix = None
        if retained is not None:
            old, first = retained
            _identity(old)
            if (old.store.file != a.store.file or old.identity != a.identity
                    or (old.device,old.inode) != (a.device,a.inode)
                    or old.generation + 1 != a.generation or first not in digests):
                raise Hold("archive predecessor")
            prefix = (old.generation, first, old.head)
        if a.store.checkpoint(retained=prefix) != dict(store=a.identity, generation=a.generation, head=a.head):
            raise Hold("checkpoint")
        yield {digest:a.store.read_bytes(digest, size) for digest, size, _ in rows}
        _identity(a)
        db.execute("ROLLBACK")


class _Ports:
    """Concrete R7 ReadPorts. Never derive observed metadata from desired pins."""
    def __init__(self, stack, originals, records, pins, current, authority, revocation):
        self.stack, self.originals, self.records = stack, originals, records
        self.pins, self.current = pins, current
        self.authority, self.revocation = authority, revocation
        self.last_tick = 0

    def _pair(self, reading, sample):
        if not join._current(reading, self.current, self.pins) or reading.tick < self.last_tick:
            raise Hold("authority unavailable")
        item = sample()
        if (type(item) is not Revocation or not join._valid(item.cut) or item.cut != self.current
                or type(item.issuer) is not str or item.issuer != self.pins.issuer.hex()
                or type(item.generation) is not int or item.generation != self.pins.generation
                or item.revoked is not False or type(item.tick) is not int
                or not reading.tick <= item.tick < self.pins.expires):
            raise Hold("revocation unavailable")
        self.last_tick = item.tick
        return reading

    def before(self):
        return self._pair(self.authority.before(), self.revocation.before)

    def confirm(self):
        return self._pair(self.authority.confirm(), self.revocation.confirm)

    def _record(self, index):
        original, expected = self.originals[index], self.records[index]
        if (type(original) is not Original or not join.valid_binding(original.observed)
                or original.observed != expected):
            raise Hold("original binding")
        data = self.stack.enter_context(_snapshot(original.archive, {expected.sha256}, expected.size))
        return original.observed, data[expected.sha256]

    def registrar_enroll(self): return self._record(0)
    def issuer_grant(self): return self._record(1)
    def custody_ready(self): return self._record(2)
    def observer_arm(self): return self._record(3)


def compare(packet, common, descriptor, expected, *, pins, readiness, records, current,
            archive: Archive, originals: tuple[Original, ...], history: HistorySource,
            authority: AuthoritySource, revocation: RevocationSource, _reads: ExitStack | None = None):
    """Verify one exact archived scope. No historical status can grant current use."""
    held = prior._hold
    try:
        if type(packet) is not bytes or type(expected) is not prior.Expected:
            return held("HOLD_INPUT")
        stage = p.inspect(packet)["reason"]
        if expected.history_state == "UNKNOWN" or stage == "HOLD_ORIGINAL_READBACK_ONLY":
            return held("HOLD_ORIGINAL_READBACK_ONLY")
        if stage != "HOLD_SYNTHETIC_STRUCTURE_ONLY":
            return held(stage)
        if (expected.history_state not in ("NO_PRIOR_REFERENCE_ONLY", "TERMINAL_REFERENCE_ONLY")
                or type(originals) is not tuple or len(originals) != len(join.STAGES)
                or history is authority or history is revocation or authority is revocation):
            return held("HOLD_SOURCE_SCOPE")
        last = ("authority_terminal" if expected.history_state == "TERMINAL_REFERENCE_ONLY"
                else "authority_no_prior_scope")
        refs = {k:expected.references[k] for k in ("outer_intake","latest_head","revocation_head",last)}
        latest = history.before()
        if (type(latest) is not bytes or not 0 < len(latest) <= p.SIZE
                or sha256(latest).hexdigest() != refs["latest_head"]):
            return held("HOLD_PRIOR_HEAD")
        # The supervisor may already own an outer read scope spanning
        # post-confirmation checks. Do not reopen these five snapshots
        # in that case. Standalone R8 retains its original local lifetime.
        if _reads is not None and type(_reads) is not ExitStack:
            return held("HOLD_SOURCE_SCOPE")
        with (ExitStack() if _reads is None else nullcontext(_reads)) as stack:
            data = stack.enter_context(_snapshot(archive, set(refs.values()), p.SIZE))
            projections = {name:data[digest] for name,digest in refs.items()}
            ports = _Ports(stack, originals, records, pins, current, authority, revocation)
            result = join.compare(packet, common, projections, descriptor, expected,
                                  pins=pins, readiness=readiness, records=records,
                                  current=current, ports=ports)
            if result["reason"] != "HOLD_SYNTHETIC_READINESS_MATCH_ONLY":
                return result
            confirmed = history.confirm()
            if type(confirmed) is not bytes or confirmed != latest:
                return held("HOLD_PRIOR_CHANGED")
        return held("HOLD_SYNTHETIC_PERSISTED_MATCH_ONLY")
    except Exception:
        # Missing or ambiguous reads never authorize creating, restoring or
        # replaying a record. Never emit paths, source names, payloads or errors.
        return held("HOLD_ARCHIVE_OR_SOURCE")
