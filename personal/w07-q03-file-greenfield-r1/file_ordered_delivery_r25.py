"""Q03 FILE R25: serialized E2 loan and current/revocation verifier.

Run in a protected committer with its OWN one-use E2 grant. The verifier owns
the held signed records. Launcher supplies a dedicated, authenticated, private
duplex pipe, qualified pins, integrity-protected stores and clock/floor; not
request fields. The pipe protocol correlates replies, it does NOT establish
their origin. All effective local revocations must use Authority.revoke on
the same E2 store. Other heads are sampled, not atomically locked. No issuer,
grant API, retry, terminal publication, or rollback-proof root here.
"""
from contextlib import closing
from dataclasses import asdict, dataclass
from hashlib import sha256
from io import FileIO
import json
import msvcrt
import os
import sqlite3

from file_authority_order import Authority, pin, tick
from file_authority_snapshot import AuthoritySnapshot, scope_pin
from file_delivery_r24 import (Admission, Current, Hold, deliver_positive_once,
                              inspect_delivery, _path)
from file_terminal_r1 import Cut
from held_reader_r25 import require_protected_reader

_TAG = b"DF.W07.FILE.E2.ORDERED.R25\0"


def _need(condition, error="R25_ORDER_UNKNOWN_NO_RETRY"):
    if not condition:
        raise Hold(error)


def order_store_id(path):
    """Provisioning only. Pin on a protected, local Windows volume/parent."""
    s = _path(path).stat()
    _need(s.st_ino > 0 and s.st_dev > 0, "R25_ORDER_STORE_UNKNOWN")
    return sha256(_TAG + b"store" + s.st_dev.to_bytes(8, "big")
                  + s.st_ino.to_bytes(16, "big")).digest()


@dataclass(frozen=True)
class Order:
    store: bytes
    epoch: bytes
    cut: Cut
    descriptor: object
    token: object

    def binding(self, approved):
        _need(type(approved) is Admission and pin(self.store) and pin(self.epoch)
              and type(self.cut) is Cut, "R25_ORDER_CONFIGURATION")
        # The actual typed pins are checked by the held-reader veto on every use.
        policy = json.dumps([asdict(self.descriptor), asdict(self.token)],
                            sort_keys=True, separators=(",", ":"), allow_nan=False)
        return sha256(_TAG + approved.digest() + self.store + self.epoch
                      + b"".join(self.cut.fields()) + policy.encode("ascii")).digest()


def serve_current_once(peer, snapshot, approved, order, phase):
    """Single verifier-side exchange. Use a dedicated peer per attempt.

    Caller supplies phases 0,1,2,3 in order; close the channel on any fault.
    No unpickling, peer-supplied keys, role changes, or pathname lookups.
    """
    _need(type(snapshot) is AuthoritySnapshot and type(order) is Order
          and type(phase) is int and 0 <= phase <= 3)
    expected = order.binding(approved)
    _need(snapshot._scope[0] == scope_pin(approved.enrollment)
          and snapshot.admitted_cut == order.cut, "R25_CURRENT_WRONG_SCOPE")
    _need(peer.poll(5), "R25_CURRENT_TIMEOUT")
    frame = peer.recv_bytes(65)
    _need(len(frame) == 65 and frame[:33] == expected + bytes([phase]) and pin(frame[33:]),
          "R25_CURRENT_WRONG_REQUEST")
    _need(snapshot.current() == order.cut, "R25_CURRENT_CHANGED")
    peer.send_bytes(sha256(_TAG + b"observed" + frame).digest())


def _sample(peer, binding, phase):
    frame = binding + bytes([phase]) + os.urandom(32)
    peer.send_bytes(frame)
    _need(peer.poll(5), "R25_CURRENT_TIMEOUT")
    _need(peer.recv_bytes(32) == sha256(_TAG + b"observed" + frame).digest(),
          "R25_CURRENT_MISMATCH")


def _completion(binding, bundle, carrier_digest):
    _need(all(pin(item) for item in (binding, bundle, carrier_digest)))
    return sha256(_TAG + b"completion" + binding + bundle + carrier_digest).digest()


def deliver_ordered_once(owned_stream, *, order, order_path, floor, now, peer,
                         approved, **delivery):
    """One transfer. Only a jointly recorded local candidate, not a release.

    Launcher retains ownership of the pre-authenticated peer and must close it
    at return. A missing ACK, any error, or ambiguous commit always means HOLD.
    """
    _need(type(owned_stream) is FileIO and not owned_stream.closed and owned_stream.closefd,
          "OWNED_UNBUFFERED_ORIGINAL_REQUIRED")
    transferred = False
    try:
        _need(type(order) is Order and tick(floor) and floor > 0 and callable(now)
              and peer is not None and delivery.keys() == {
                  "protected_install", "journal", "handoff", "authority_path", "custody_path",
                  "ref", "artifact", "raw", "writer_sig", "observer_sig", "reader_sig"},
              "R25_ORDER_CONFIGURATION")
        path = _path(order_path)
        binding = order.binding(approved)
        e = approved.enrollment
        ticket = e.attempt
        original = delivery["ref"].original
        _need(original.binding() == approved.original_binding
              and (original.attempt, original.generation, original.lease) ==
                  (ticket, e.generation, e.lease), "R25_ORDER_SCOPE")
        plan = (ticket + e.generation + e.lease + original.file_id
                + original.volume.to_bytes(8, "big") + original.size.to_bytes(8, "big")
                + original.digest)
        ctx = (e.run, e.context, approved.returned_pin)
        handle = msvcrt.get_osfhandle(owned_stream.fileno())
        def veto():
            try:
                _need(require_protected_reader(handle, order.descriptor, order.token) is True)
            except Exception as exc:
                raise Hold("R25_READER_VETO") from exc

        veto()
        # Keep the order DB open without delete-sharing through the last commit.
        # A copy or redirection to another DB is not the pinned store.
        with path.open("rb", buffering=0) as held:
            def check_store():
                _need(order_store_id(path) == order.store
                      and os.path.samestat(os.fstat(held.fileno()), path.stat()),
                      "R25_ORDER_STORE_CHANGED")
            check_store()
            _need(not os.path.samestat(os.fstat(held.fileno()), os.fstat(owned_stream.fileno()))
                  and all(not path.samefile(_path(delivery[k])) for k in
                          ("authority_path", "custody_path", "journal")), "R25_ORDER_STORE_ALIAS")
            authority = Authority(path, order.epoch)
            borrow = authority.step("borrow", ticket, binding, os.urandom(32), now=now, floor=floor)
            _need(borrow is not None, "R25_REFUSED_OR_SPENT_NO_RETRY")
            after = os.urandom(32)
            check_store()
            intent = authority._begin_read_effect(ticket, binding, os.urandom(32),
                                                  after, now, borrow)
            _need(intent is not None)
            result = None

            def effect(db, sampled):
                nonlocal result, transferred
                check_store()
                window = db.execute(
                    "SELECT g.begin_ms,g.end_ms FROM grants g JOIN effect_intent i USING(ticket) "
                    "WHERE g.ticket=? AND g.binding=? AND g.phase=2 AND i.followup=?",
                    (ticket, binding, after)).fetchone()
                _need(window and all(map(tick, window)) and window[0] <= sampled < window[1])
                _need(db.execute("INSERT OR IGNORE INTO seen VALUES(?)", (after,)).rowcount == 1)
                previous = sampled
                phase = 0

                def check_current():
                    nonlocal previous
                    _sample(peer, binding, phase)
                    check_store()
                    actual = now()
                    _need(tick(actual) and previous <= actual < window[1], "R25_WINDOW_UNKNOWN")
                    previous = actual

                def ordered(which, native_plan, context):
                    nonlocal phase
                    _need(which == phase < 3 and native_plan == plan and context == ctx)
                    veto()
                    check_current()
                    phase += 1
                    return Current.VERIFIED_CURRENT_WITH_EFFECT_ORDER

                # BEGIN IMMEDIATE spans B23 actual read/EOF, original close,
                # R24 SPENT -> ASSEMBLED_LOCAL, and the last live recheck.
                # The R24 port owns cleanup even on an uncertain close.
                transferred = True
                result = deliver_positive_once(owned_stream, approved=approved,
                                               ordered_authority=ordered, **delivery)
                _need(phase == 3 and owned_stream.closed)
                bundle = result[0].bundle
                carrier_digest = sha256(result[1].encode("ascii")).digest()
                _need(inspect_delivery(delivery["journal"], approved) ==
                      ("ASSEMBLED_LOCAL", bundle, carrier_digest))
                # Separate additive table in the dedicated E2 order store.
                # R24 delivery schema and the original read store are untouched.
                db.execute("CREATE TABLE IF NOT EXISTS delivery_commit_r25("
                           "ticket BLOB PRIMARY KEY, completion BLOB NOT NULL)")
                db.execute("INSERT INTO delivery_commit_r25 VALUES(?,?)",
                           (ticket, _completion(binding, bundle, carrier_digest)))
                check_current()
                db.execute("INSERT INTO verified_read VALUES(?,?,?,?)",
                           (ticket, binding, original.size, original.digest))
                _need(db.execute("UPDATE grants SET phase=3 WHERE ticket=? AND binding=? "
                                 "AND phase=2", (ticket, binding)).rowcount == 1)
                return previous

            ordinal = authority._transition(effect, now, intent)
            _need(ordinal is not None and result is not None)
            check_store()
            return result
    except Hold:
        raise
    except Exception as exc:
        raise Hold("R25_ORDER_UNKNOWN_NO_RETRY") from exc
    finally:
        if not transferred and not owned_stream.closed:
            try:
                owned_stream.close()
            except Exception as exc:
                raise Hold("R25_CLOSE_UNKNOWN_NO_RETRY") from exc


def inspect_ordered(order_path, order, floor, approved, original, journal):
    """Read only. R24 ASSEMBLED_LOCAL is insufficient after a split commit.

    Never authorizes retry or release. Requires external continuity of BOTH
    logs and an authenticated minimum ordinal; no claim for full-host restore.
    """
    try:
        path = _path(order_path)
        _need(type(order) is Order and tick(floor) and floor > 0 and order_store_id(path) == order.store)
        binding = order.binding(approved)
        _need(original.binding() == approved.original_binding)
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True, timeout=3)) as db:
            db.execute("BEGIN")
            anchor = db.execute("SELECT epoch,ordinal FROM anchor WHERE id=1").fetchone()
            _need(anchor and anchor[0] == order.epoch and tick(anchor[1]) and anchor[1] >= floor)
            rows = db.execute(
                "SELECT g.phase,g.binding,v.binding,v.size,v.sha256 FROM grants g "
                "JOIN effect_intent i USING(ticket) JOIN seen s ON s.challenge=i.followup "
                "JOIN verified_read v ON v.ticket=g.ticket WHERE g.ticket=? LIMIT 2",
                (approved.enrollment.attempt,)).fetchall()
            _need(rows == [(3, binding, binding, original.size, original.digest)])
            local, bundle, carrier = inspect_delivery(journal, approved)
            _need(local == "ASSEMBLED_LOCAL" and order_store_id(path) == order.store)
            joint = db.execute("SELECT completion FROM delivery_commit_r25 "
                               "WHERE ticket=? LIMIT 2",(approved.enrollment.attempt,)).fetchall()
            _need(joint == [(_completion(binding, bundle, carrier),)])
            return "ORDERED_LOCAL_NO_RETRY", bundle, carrier
    except Exception:
        return "UNKNOWN_NO_RETRY", None, None
