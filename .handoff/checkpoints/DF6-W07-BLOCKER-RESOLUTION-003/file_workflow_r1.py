"""FILE custody handoff and current-response reconciliation, not authority.

The state DBs are distinct staging/role records. They do not authenticate a
caller, sign a response, read an ETL, roll back an external effect, or prove
rollback resistance against their administrator. All trusted context is
supplied by an independently admitted adapter, not obtained from these DBs.
"""
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import sqlite3


class Hold(RuntimeError):
    pass


_S = {
    "custody": (0x44464333, """
        CREATE TABLE intent(
            attempt BLOB PRIMARY KEY, generation BLOB NOT NULL,
            object_pin BLOB NOT NULL, payload_pin BLOB NOT NULL,
            writer BLOB NOT NULL, reader BLOB NOT NULL,
            state TEXT NOT NULL, reread_receipt BLOB);
        """),
    "current": (0x44464133, """
        CREATE TABLE head(scope BLOB PRIMARY KEY, epoch BLOB NOT NULL,
              ordinal BLOB NOT NULL, anchor BLOB NOT NULL);
        CREATE TABLE request(challenge BLOB PRIMARY KEY, scope BLOB NOT NULL,
              ticket BLOB NOT NULL, attempt BLOB NOT NULL, generation BLOB NOT NULL,
              epoch BLOB NOT NULL, ordinal BLOB NOT NULL, anchor BLOB NOT NULL,
              state TEXT NOT NULL, response_pin BLOB);
        """),
}


def _pin(x):
    if type(x) is not bytes or len(x) != 32 or not any(x):
        raise Hold("BAD_PIN")
    return x


def _u64(v):
    if type(v) is not int or not 0 < v < 2**64:
        raise Hold("BAD_ORDINAL_OR_TIME")
    return v.to_bytes(8, "big")


def provision_empty(path, kind):
    """Separate deliberate provisioning step; never called by open or recovery."""
    app, schema = _S[kind]
    p = Path(path)
    with p.open("xb"):
        pass
    with _connection(p, False) as db:
        if db.execute("PRAGMA journal_mode=DELETE").fetchone()[0] != "delete":
            raise Hold("JOURNAL_MODE")
        try:
            db.executescript("BEGIN IMMEDIATE;\n" + schema + "\nPRAGMA application_id=" +
                             str(app) + ";\nCOMMIT;")
        except sqlite3.Error as e:
            raise Hold("PROVISION_UNKNOWN_NO_RETRY") from e


@contextmanager
def _connection(path, read_only):
    p = Path(path).absolute()
    uri = p.as_uri() + ("?mode=ro" if read_only else "?mode=rw")
    db = sqlite3.connect(uri, uri=True, timeout=1.0, isolation_level=None)
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        if read_only:
            db.execute("PRAGMA query_only=ON")
        else:
            db.execute("PRAGMA synchronous=EXTRA")
        yield db
    finally:
        db.close()


@contextmanager
def _db(path, kind, ro=False):
    try:
        with _connection(path, ro) as db:
            if db.execute("PRAGMA application_id").fetchone()[0] != _S[kind][0]:
                raise Hold("WRONG_STORE_ROLE")
            if db.execute("PRAGMA journal_mode").fetchone()[0] != "delete":
                raise Hold("JOURNAL_MODE")
            if not ro:
                db.execute("BEGIN IMMEDIATE")
            yield db
            if not ro:
                # COMMIT failure may be ambiguous to the caller: no external
                # operation may be repeated on this key to resolve it.
                db.execute("COMMIT")
    except sqlite3.Error as e:
        raise Hold("DB_OUTCOME_UNKNOWN_READ_ONLY_RECONCILE") from e


@dataclass(frozen=True)
class Custody:
    attempt: bytes
    generation: bytes
    object_pin: bytes
    payload_pin: bytes
    writer: bytes
    reader: bytes

    def fields(self):
        x = tuple(_pin(v) for v in (self.attempt, self.generation, self.object_pin,
                                    self.payload_pin, self.writer, self.reader))
        if self.writer == self.reader:
            raise Hold("ROLE_COLLISION")
        return x


def observe_custody(path, attempt):
    """Does not open the actual record or create a store. None is not a grant."""
    with _db(path, "custody", ro=True) as db:
        return db.execute("SELECT state,reread_receipt FROM intent WHERE attempt=?",
                          (_pin(attempt),)).fetchone()


def _record(path, binding, final):
    with _db(path, "custody") as db:
        n = db.execute("UPDATE intent SET state=? WHERE attempt=? AND state='INTENT'",
                       (final, binding.attempt)).rowcount
        if n != 1:
            raise Hold("INTENT_CHANGED_READ_ONLY_RECONCILE")


def publish_once(path, binding, raw, native_seal):
    """Call the configured writer adapter only after persisting INTENT.

    Adapter returns BR002 native seal outcome 0, 1 or 2; it may only operate on
    the already admitted held receipt artifact. An existing attempt, including
    INTENT after a crash, never admits a second adapter invocation.
    """
    fields = binding.fields()
    if type(raw) is not bytes or not raw or len(raw) > 4*1024*1024 or (
            sha256(raw).digest() != binding.payload_pin):
        raise Hold("WRONG_PAYLOAD")
    with _db(path, "custody") as db:
        if db.execute("SELECT 1 FROM intent WHERE attempt=?",fields[:1]).fetchone():
            raise Hold("ALREADY_RESERVED_NO_RETRY")
        db.execute("INSERT INTO intent VALUES (?,?,?,?,?,?,'INTENT',NULL)", fields)
    try:
        state = native_seal(binding, raw)
    except Exception:
        _record(path, binding, "UNKNOWN")
        raise Hold("WRITER_UNKNOWN_NO_RETRY") from None
    if type(state) is not int:
        state = 1
    final = {0:"REFUSED_NO_WRITE", 1:"UNKNOWN",
             2:"FLUSHED_NOT_PUBLISHED"}.get(state,"UNKNOWN")
    _record(path, binding, final)
    return final


def reconcile_readback(path, binding, verified_reader, reread_receipt, observed_raw):
    """The *committer*, not the read-only reader, correlates a verified receipt.

    Inputs must come from the authenticated, separate reader and from actual
    complete byte verification. This records the correlation, not trust.
    """
    fields = binding.fields()
    if _pin(verified_reader) != binding.reader:
        raise Hold("WRONG_READER")
    if type(observed_raw) is not bytes or not observed_raw or len(observed_raw) > 4*1024*1024 or (
            sha256(observed_raw).digest() != binding.payload_pin):
        raise Hold("READBACK_BYTES_MISMATCH")
    with _db(path, "custody") as db:
        row = db.execute("SELECT attempt,generation,object_pin,payload_pin,writer,reader,"
                         "state FROM intent WHERE attempt=?",fields[:1]).fetchone()
        if not row or row[:6] != fields or row[6] not in (
                "INTENT", "UNKNOWN", "FLUSHED_NOT_PUBLISHED"):
            raise Hold("CANNOT_RECONCILE")
        db.execute("UPDATE intent SET state='MATCHED_READBACK',reread_receipt=? "
                   "WHERE attempt=?", (_pin(reread_receipt),binding.attempt))


@dataclass(frozen=True)
class TrustedCut:
    scope: bytes
    epoch: bytes
    ordinal: int
    anchor: bytes

    def fields(self):
        # anchor is independently validated current-source evidence, NOT the
        # SHA of a BR002 per-challenge response. That response has no anchor.
        return (_pin(self.scope),_pin(self.epoch),_u64(self.ordinal),_pin(self.anchor))


@dataclass(frozen=True)
class CurrentQuery:
    challenge: bytes
    ticket: bytes
    attempt: bytes
    generation: bytes
    cut: TrustedCut

    def fields(self):
        s,e,n,a=self.cut.fields()
        return (_pin(self.challenge),s,_pin(self.ticket),_pin(self.attempt),
                _pin(self.generation),e,n,a)


def _head_is_current(db, cut, *, may_advance):
    scope,epoch,ordinal,anchor=cut.fields()
    row=db.execute("SELECT epoch,ordinal,anchor FROM head WHERE scope=?", (scope,)).fetchone()
    if row and (row[0] != epoch or ordinal < row[1] or
                (ordinal == row[1] and anchor != row[2])):
        raise Hold("EPOCH_ROLLBACK_OR_EQUIVOCATION")
    if may_advance and (not row or ordinal > row[1]):
        db.execute("INSERT INTO head VALUES(?,?,?,?) ON CONFLICT(scope) DO UPDATE "
                   "SET ordinal=excluded.ordinal,anchor=excluded.anchor",
                   (scope,epoch,ordinal,anchor))
    if not may_advance and row != (epoch,ordinal,anchor):
        raise Hold("HEAD_MOVED_READ_ONLY_RECONCILE")


def prepare_current(path, q):
    """Reserve a new, independently generated challenge before any query."""
    vals=q.fields()
    with _db(path, "current") as db:
        if db.execute("SELECT 1 FROM request WHERE challenge=?",vals[:1]).fetchone():
            raise Hold("CHALLENGE_ALREADY_RESERVED_NO_RETRY")
        _head_is_current(db,q.cut,may_advance=True)
        db.execute("INSERT INTO request VALUES(?,?,?,?,?,?,?,?,'PREPARED',NULL)",vals)


def observe_current(path, challenge):
    with _db(path,"current",ro=True) as db:
        return db.execute("SELECT state,response_pin FROM request WHERE challenge=?",
                          (_pin(challenge),)).fetchone()


def finish_current(path, q, external_cut, body, signature, native_verify):
    """Use genuine BR002 verifier adapter plus independently verified fresh cut.

    Callback must use approved key, independently trusted time and the exact
    expected query, returning the BR002 numeric verdict. The result records
    an observation, not a new authorization or reusable execution grant.
    """
    vals=q.fields()
    if not isinstance(external_cut,TrustedCut) or external_cut.fields()!=q.cut.fields():
        raise Hold("NO_EXACT_INDEPENDENT_CURRENT_CUT")
    with _db(path,"current") as db:
        existing=db.execute("SELECT challenge,scope,ticket,attempt,generation,epoch,"
                            "ordinal,anchor,state FROM request WHERE challenge=?",
                            vals[:1]).fetchone()
        if existing!=(*vals,"PREPARED"):
            raise Hold("NOT_PREPARED_NO_RETRY")
        _head_is_current(db,external_cut,may_advance=False)
        if (type(body) is not bytes or len(body)!=232 or type(signature) is not bytes or
                len(signature)!=64 or body[:8]!=b"DFW7FCR1" or body[8] not in (0,1) or
                any(body[9:16]) or body[16:208] !=
                q.ticket+q.attempt+q.generation+q.cut.scope+q.challenge+q.cut.epoch or
                body[208:216]!=vals[6]):
            outcome="HOLD_MISMATCH"
            proof=None
        else:
            verdict=native_verify(q,body,signature)
            outcome=("OBSERVED_ALLOWED_NOT_A_GRANT" if type(verdict) is int and verdict==6 and body[8]==1 else
                     "OBSERVED_SIGNED_DENIAL" if type(verdict) is int and verdict==5 and body[8]==0 else "HOLD_UNVERIFIED")
            proof=sha256(body+signature).digest()
        db.execute("UPDATE request SET state=?,response_pin=? WHERE challenge=?",
                   (outcome,proof,q.challenge))
    return outcome
