"""R26: scoped one-use continuity witness protocol, not an authority to act.

Install one independently provisioned P-256 verification point per lane
and external register incarnation. Never take it from the request or reply.
The committer uses an already authenticated, bounded, private channel to
that witness. The witness must independently admit its peer, operation,
project, stable ticket, binding and floor, and check that its current key
and durable register belong to the admitted installation. Never recreate
a missing register or silently start a fresh namespace after restore.

The register is outside the application's restore boundary. The CAS must
be linearizable, durable before it answers, and never reuse tombstones.
A process-local or co-restorable implementation proves *no* such property.
Receipt of a reservation is only an extra veto, not a grant. The existing
ordered/current, custody and signature checks remain mandatory. A lost
reply has unknown effect; never repeat reserve, commit, or delivery. Only
inspect against an independently recomputed complete local result. Even
a positive match is not a retry, whole-machine rollback proof, acceptance,
or a defense against resuming a live VM snapshot mid-effect.
"""
from dataclasses import dataclass
from hashlib import sha256
from os import urandom
from struct import Struct
from time import monotonic_ns
from typing import Callable

# This key purpose does not replace any existing Ed25519 or role signature.
_TAG = b"DistillFlow/W07/continuity/1\0"
_LANES = {"FILE": 1, "Q02": 2, "Q04": 3}
_ZERO = bytes(32)
# op, lane, key digest, project, ticket, order binding, floor, challenge,
# original reservation token for commit, completion for commit or inspection
_FRAME = Struct(">cB32s32s32s32sQ32s32s32s")
REPLY_BYTES = 32 + 64


def _need(ok):
    if ok is not True:
        raise ValueError("CONTINUITY_UNKNOWN_NO_RETRY")


def _pin(value, width=32):
    return type(value) is bytes and len(value) == width and any(value)


def _verify(key, signature, body):
    # Same ECCPUBLICBLOB / SHA256 / raw r||s Windows CNG verifier as the
    # pinned CP002 Q02 signed_source._cng, without importing its ETL graph.
    import ctypes as c
    lib = c.WinDLL("bcrypt.dll", winmode=0x800)
    ptr, wide, word = c.c_void_p, c.c_wchar_p, c.c_uint32
    alg, pub = ptr(), ptr()
    open_alg, close_alg = lib.BCryptOpenAlgorithmProvider, lib.BCryptCloseAlgorithmProvider
    load_key, destroy_key = lib.BCryptImportKeyPair, lib.BCryptDestroyKey
    verify = lib.BCryptVerifySignature
    open_alg.argtypes = [c.POINTER(ptr), wide, wide, word]
    close_alg.argtypes = [ptr, word]
    load_key.argtypes = [ptr, ptr, wide, c.POINTER(ptr), ptr, word, word]
    destroy_key.argtypes = [ptr]
    verify.argtypes = [ptr, ptr, ptr, word, ptr, word, word]
    blob = b"ECS1" + (32).to_bytes(4, "little") + key
    _need(open_alg(c.byref(alg), "ECDSA_P256", None, 0) == 0)
    try:
        _need(load_key(alg, None, "ECCPUBLICBLOB", c.byref(pub), blob, len(blob), 0) == 0)
        try:
            _need(verify(pub, None, sha256(body).digest(), 32, signature, 64, 0) == 0)
        finally:
            _need(destroy_key(pub) == 0)
    finally:
        _need(close_alg(alg, 0) == 0)


def _request(op, lane, key, project, ticket, binding, floor, challenge, token, completion):
    _need(type(op) is bytes and op in (b"R", b"C", b"I"))
    _need(type(lane) is str and lane in _LANES and _pin(key, 64))
    _need(type(floor) is int and 0 < floor < 2**63 - 1)
    _need(all(map(_pin, (project, ticket, binding, challenge))))
    _need(_pin(token) if op == b"C" else type(token) is bytes and token == _ZERO)
    _need(_pin(completion) if op != b"R" else type(completion) is bytes and completion == _ZERO)
    return _TAG + _FRAME.pack(op, _LANES[lane], sha256(key).digest(), project, ticket,
                              binding, floor, challenge, token, completion)


@dataclass(frozen=True, slots=True)
class Continuity:
    public_key: bytes
    exchange: Callable[[bytes], bytes]
    lane: str = "FILE"

    def __post_init__(self):
        _need(_pin(self.public_key, 64) and callable(self.exchange))
        _need(type(self.lane) is str and self.lane in _LANES)

    def _ask(self, op, project, ticket, binding, floor, token, completion):
        try:
            frame = _request(op, self.lane, self.public_key, project, ticket,
                             binding, floor, urandom(32), token, completion)
            start = monotonic_ns()
            reply = self.exchange(frame)  # exactly once, never retry transport
            _need(type(reply) is bytes and len(reply) == REPLY_BYTES)
            result = reply[:32]
            _need(_pin(result) if op == b"R" else result == completion)
            _verify(self.public_key, reply[32:], frame + result)
            _need(0 <= monotonic_ns() - start <= 5_000_000_000)
            return result
        except Exception as exc:
            raise ValueError("CONTINUITY_UNKNOWN_NO_RETRY") from exc

    def reserve(self, project, ticket, binding, floor):
        return self._ask(b"R", project, ticket, binding, floor, _ZERO, _ZERO)

    def commit(self, project, ticket, binding, floor, token, completion):
        self._ask(b"C", project, ticket, binding, floor, token, completion)
        return True

    def inspect(self, project, ticket, binding, floor, completion):
        self._ask(b"I", project, ticket, binding, floor, _ZERO, completion)
        return True


@dataclass(frozen=True, slots=True)
class AdmittedCut:
    """Witness-side facts from a protected installation and current peer.

    Not deserialized from the committer. Bind exactly one permitted operation;
    even an admitted reader cannot use INSPECT to mutate the register.
    """
    operation: bytes
    lane: str
    public_key: bytes
    project: bytes
    ticket: bytes
    binding: bytes
    floor: int


def respond(frame, *, cut, read, compare_exchange, sign):
    """One admitted server call. Route to the independently held register.

    read(key) returns the exact latest digest, or fails. compare_exchange
    (key, expected, desired) returns literal True only after durable transition;
    expected None means insert-if-never-present, not an absence inference from
    a failed or stale read. sign(body) returns P-256/SHA256 raw r||s. Never
    send a failure as a success frame or export the signing key.
    """
    _need(type(frame) is bytes and len(frame) == len(_TAG) + _FRAME.size)
    _need(type(cut) is AdmittedCut and callable(sign))
    op, _, _, project, ticket, binding, floor, challenge, token, completion = (
        _FRAME.unpack_from(frame, len(_TAG)))
    _need(frame == _request(cut.operation, cut.lane, cut.public_key, cut.project,
                            cut.ticket, cut.binding, cut.floor, challenge, token, completion))
    # The ledger key must NOT include mutable approval, key, binding or floor:
    # replacing any of these must not permit another reservation for a ticket.
    slot = sha256(_TAG + b"slot" + bytes([_LANES[cut.lane]]) + project + ticket).digest()
    scope = _TAG + slot + sha256(cut.public_key).digest() + binding + floor.to_bytes(8, "big")
    def reserved(handle):
        return sha256(scope + b"reserved" + handle).digest()
    terminal = sha256(scope + b"committed" + completion).digest()
    if op == b"R":
        result = urandom(32)
        _need(_pin(result))
        _need(compare_exchange(slot, None, reserved(result)))
    elif op == b"C":
        _need(compare_exchange(slot, reserved(token), terminal))
        result = completion
    else:
        observed = read(slot)
        _need(_pin(observed) and observed == terminal)
        result = completion
    body = frame + result
    signature = sign(body)
    _need(_pin(signature, 64))
    _verify(cut.public_key, signature, body)
    return result + signature


# Optional witness-side adapter for a separately managed, protected SQLite
# store. Never provision the store during a request. A restored copy on ANY
# machine is NOT a non-rollback root. Require independently verified storage
# and current incarnation before admitting the service. Provision offline with
# this schema and one 32-byte registered store id; no reset/delete/list API.
SCHEMA = """
CREATE TABLE incarnation(id INTEGER PRIMARY KEY CHECK(id=1), pin BLOB NOT NULL);
CREATE TABLE witness(ticket BLOB PRIMARY KEY NOT NULL CHECK(length(ticket)=32),
                     head BLOB NOT NULL CHECK(length(head)=32),
                     final INTEGER NOT NULL CHECK(final IN (0,1))) WITHOUT ROWID;
"""


@dataclass(frozen=True, slots=True)
class WitnessStore:
    path: object
    store_id: bytes

    def _run(self, slot, *, read, expected=None, desired=None):
        from contextlib import closing
        from pathlib import Path
        import sqlite3
        _need(_pin(self.store_id) and _pin(slot))
        p = Path(self.path)
        _need(p.is_absolute() and p.resolve(strict=True) == p and p.is_file())
        uri = p.as_uri() + ("?mode=ro" if read else "?mode=rw")
        with closing(sqlite3.connect(uri, timeout=2, uri=True, isolation_level=None)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN" if read else "BEGIN IMMEDIATE")
            # Do not sign success on a trigger-suppressed/deleted INSERT,
            # shadow view, or altered uniqueness/ownership schema. Dedicated
            # v1 store only, with the exact migration above, not an app DB.
            migration = SCHEMA.strip().rstrip(";").split(";\n")
            _need(db.execute("SELECT type,name,sql FROM sqlite_schema "
                             "ORDER BY name LIMIT 3").fetchall() ==
                  [("table", "incarnation", migration[0]), ("table", "witness", migration[1])])
            _need(db.execute("SELECT id,pin FROM incarnation LIMIT 2").fetchall()
                  == [(1, self.store_id)])
            if read:
                values = db.execute("SELECT head,final FROM witness WHERE ticket=? LIMIT 2",
                                    (slot,)).fetchall()
                _need(len(values) == 1 and values[0][1] == 1 and _pin(values[0][0]))
                result = values[0][0]
            else:
                _need(_pin(desired))
                if expected is None:
                    cursor = db.execute("INSERT INTO witness VALUES(?,?,0) "
                                        "ON CONFLICT(ticket) DO NOTHING", (slot, desired))
                else:
                    _need(_pin(expected))
                    cursor = db.execute("UPDATE witness SET head=?,final=1 "
                                        "WHERE ticket=? AND head=? AND final=0",
                                        (desired, slot, expected))
                _need(cursor.rowcount == 1 and db.total_changes == 1)
                _need(db.execute("SELECT head,final FROM witness WHERE ticket=? LIMIT 2",
                                 (slot,)).fetchall() == [(desired, int(expected is not None))])
                result = True
            db.execute("COMMIT")
            return result

    def read(self, slot):
        return self._run(slot, read=True)

    def compare_exchange(self, slot, expected, desired):
        return self._run(slot, read=False, expected=expected, desired=desired)
