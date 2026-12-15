"""FILE R26. One protected launcher transfer to an independently admitted peer.

Use only inside the two separately installed endpoints. Inject the immutable
Installation, per-process pins, dedicated local Windows pipe and fresh secret
from the trusted launcher, never from the job, wire, a restored log or argv.
The verifier owns the server end. Protect the launcher, complete application
image (including Python and imports), process lifetime, DB parents and heads
externally. Local PID/token and executable checks are supplementary vetoes,
not provenance or qualification. The HMAC provides channel binding, not role
separation. The independent continuity service must durably serialize tickets
outside the rollback domain. Its receipt does not grant a read or a release.
"""
from contextlib import ExitStack, closing, contextmanager
import ctypes as c
from ctypes import wintypes as w
from dataclasses import asdict, dataclass
from hashlib import sha256
import hmac
from io import FileIO
import json
from multiprocessing.connection import PipeConnection
import os
from pathlib import Path
import sys

from file_authority_order import pin, tick
from file_authority_snapshot import AuthoritySnapshot, scope_pin
from file_custody_readback import HeldCustody
from file_delivery_r24 import Admission, Hold, _path
from file_ordered_delivery_r25 import (Order, deliver_ordered_once, inspect_ordered,
                                      order_store_id, serve_current_once)
from file_original_custody import FileAssembly
from file_positive_r15 import PositiveHandoff
from held_reader_r25 import _pins
from role_rights_r21 import TokenPin, current_token_pin
from state_continuity_r26 import Continuity

_DOMAIN = b"DF.W07.FILE.COMMISSION.R26\x00"


def _require(value, code="R26_HOLD_UNKNOWN_NO_RETRY"):
    if not value:
        raise Hold(code)


def _json(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


@dataclass(frozen=True)
class Installation:
    project: bytes
    public_key: bytes                  # P-256 continuity service, not a FILE issuer
    protected_install: Path
    order_path: Path
    journal: Path
    authority_path: Path
    custody_path: Path
    store_ids: tuple                   # order_store_id in the four path order above
    floor: int                         # authenticated E2 minimum, never read from DB
    order: Order
    approved: Admission
    expected_bundle: bytes             # independently pinned custody assembly
    release: bytes                     # qualified application package digest

    @property
    def stores(self):
        return self.order_path, self.journal, self.authority_path, self.custody_path

    def binding(self):
        _require(type(self.approved) is Admission and type(self.order) is Order
                 and all(map(pin, (self.project, self.expected_bundle, self.release)))
                 and type(self.public_key) is bytes and len(self.public_key) == 64
                 and any(self.public_key) and tick(self.floor) and self.floor > 0
                 and type(self.store_ids) is tuple and len(self.store_ids) == 4
                 and all(map(pin, self.store_ids)) and len(set(self.store_ids)) == 4
                 and self.store_ids[0] == self.order.store, "R26_INSTALL_CONFIGURATION")
        paths = (self.protected_install, *self.stores)
        _require(all(type(p) is type(Path()) and p.is_absolute() for p in paths))
        return sha256(_DOMAIN + b"install" + self.project + self.public_key + self.release
                      + self.order.binding(self.approved) + self.expected_bundle
                      + self.floor.to_bytes(8, "big") + b"".join(self.store_ids)
                      + _json([str(p) for p in paths])).digest()

    def assembly(self):
        a = self.approved
        return FileAssembly(a.enrollment, a.returned_pin, a.original_binding, self.expected_bundle)

    def scope(self):
        return self.project, self.approved.enrollment.attempt, self.binding(), self.floor


@dataclass(frozen=True)
class Launch:
    committer_pid: int
    verifier_pid: int
    verifier_token: TokenPin
    committer_exe: bytes
    verifier_exe: bytes
    launch_id: bytes                    # fresh, separately provisioned per pair


class _Pipe:
    """Counter and direction binding on a single already-connected pipe pair."""
    def __init__(self, peer, cfg, launch, secret, verifier):
        _require(type(peer) is PipeConnection and peer.readable and peer.writable
                 and type(cfg) is Installation and type(launch) is Launch and pin(secret)
                 and pin(launch.launch_id) and pin(launch.committer_exe) and pin(launch.verifier_exe)
                 and all(type(pid) is int and 0 < pid < 2**32 for pid in
                         (launch.committer_pid, launch.verifier_pid))
                 and launch.committer_pid != launch.verifier_pid, "R26_CHANNEL_CONFIG")
        reader, witness = cfg.order.token, launch.verifier_token
        _require(type(reader) is TokenPin and type(witness) is TokenPin
                 and reader.elevated is witness.elevated is False
                 and reader.sid != witness.sid and reader.authentication_id != witness.authentication_id
                 and reader.token_id != witness.token_id, "R26_PEER_COLLAPSED")
        try:
            _pins(cfg.order.descriptor, reader)
            _pins(cfg.order.descriptor, witness)
        except Exception as exc:
            raise Hold("R26_ROLE_PINS") from exc
        self.peer, self.launch = peer, launch
        self.token = witness if verifier else reader
        self.tx, self.rx = (b"V", b"C") if verifier else (b"C", b"V")
        self.sent = self.received = 0
        self.check()
        _require(os.getpid() == (launch.verifier_pid if verifier else launch.committer_pid)
                 and sha256(Path(sys.executable).read_bytes()).digest() ==
                 (launch.verifier_exe if verifier else launch.committer_exe), "R26_IMAGE_CHANGED")
        self.key = hmac.digest(secret, _DOMAIN + b"pipe" + cfg.binding() + launch.launch_id
                               + launch.committer_exe + launch.verifier_exe
                               + _json([launch.committer_pid, launch.verifier_pid, asdict(witness)]),
                               "sha256")

    def check(self):
        _require(current_token_pin() == self.token, "R26_ROLE_CHANGED")
        lib = c.WinDLL("kernel32.dll", winmode=0x800, use_last_error=True)
        for name, expected in (("Client", self.launch.committer_pid),
                               ("Server", self.launch.verifier_pid)):
            fn = getattr(lib, "GetNamedPipe" + name + "ProcessId")
            fn.argtypes, fn.restype = (w.HANDLE, c.POINTER(w.DWORD)), w.BOOL
            pid = w.DWORD()
            _require(fn(self.peer.fileno(), c.byref(pid)) and pid.value == expected,
                     "R26_PEER_PROCESS_CHANGED")

    def poll(self, timeout):
        return self.peer.poll(timeout)

    def send_bytes(self, data):
        self.check()
        tag = hmac.digest(self.key, self.tx + bytes([self.sent]) + data, "sha256")
        self.sent += 1
        self.peer.send_bytes(tag + data)

    def recv_bytes(self, n):
        _require(self.poll(5), "R26_PEER_TIMEOUT")
        packet = self.peer.recv_bytes(32 + n)
        self.check()
        tag = hmac.digest(self.key, self.rx + bytes([self.received]) + packet[32:], "sha256")
        _require(len(packet) == 32 + n and hmac.compare_digest(packet[:32], tag),
                 "R26_PEER_PROOF")
        self.received += 1
        return packet[32:]


@contextmanager
def _held(cfg):
    with ExitStack() as stack:
        _path(cfg.protected_install)
        handles = [stack.enter_context(_path(p).open("rb", buffering=0)) for p in cfg.stores]

        def check():
            for handle, path, expected in zip(handles, cfg.stores, cfg.store_ids):
                _require(order_store_id(path) == expected and
                         os.path.samestat(os.fstat(handle.fileno()), path.stat()),
                         "R26_STORE_CHANGED")
        check()
        yield check
        check()


def _joint(cfg, original):
    state, bundle, carrier = inspect_ordered(cfg.order_path, cfg.order, cfg.floor, cfg.approved,
                                             original, cfg.journal)
    _require(state == "ORDERED_LOCAL_NO_RETRY" and pin(carrier) and bundle == cfg.expected_bundle,
             "R26_JOINT_UNKNOWN_NO_RETRY")
    return bundle + carrier


def _frame(cfg, proof):
    _require(type(proof) is bytes and len(proof) == 64 and proof[:32] != proof[32:])
    return cfg.assembly().for_r1(proof[:32], proof[32:])


def _commitment(cfg, joint, proof):
    _frame(cfg, proof)
    return sha256(_DOMAIN + b"verified" + cfg.binding() + joint + proof).digest()


def serve_once(peer, *, config, launch, secret, snapshot, pair, handoff):
    """Verifier role. Consume the two held transfers and pipe, borrow snapshot.

    No request-provided key, source, pathname, authority or proof. Reconstruct
    carrier locally from independently held enrollment, bundle and R3 returns.
    """
    consumed = False
    try:
        with closing(peer):
            channel = _Pipe(peer, config, launch, secret, True)
            a, order = config.approved, config.order
            _require(type(pair) is HeldCustody and type(snapshot) is AuthoritySnapshot
                     and type(handoff) is PositiveHandoff and snapshot._scope[0] == scope_pin(a.enrollment)
                     and snapshot.admitted_cut == order.cut)
            assembly = config.assembly()
            carrier = handoff.carrier(assembly, authenticated_returned_pin=a.returned_pin)
            nonce = channel.recv_bytes(32)
            _require(pin(nonce) and snapshot.current() == order.cut)
            channel.send_bytes(nonce)
            for phase in range(4):
                serve_current_once(channel, snapshot, a, order, phase)
            _require(channel.recv_bytes(64) == assembly.bundle + sha256(carrier.encode("ascii")).digest(),
                     "R26_ASSEMBLY_MISMATCH")
            consumed = True
            verified = pair.verify_once(snapshot, assembly)
            proof = bytes.fromhex(verified["terminal_proof"] + verified["protected_original_readback"])
            _require(verified == _frame(config, proof))
            channel.send_bytes(proof)
    except Hold:
        raise
    except Exception as exc:
        raise Hold("R26_VERIFIER_UNKNOWN_NO_RETRY") from exc
    finally:
        if not consumed and type(pair) is HeldCustody:
            pair.abandon()


def commission_once(owned_stream, peer, *, config, launch, secret, exchange, now, handoff, ref,
                    artifact, raw, writer_sig, observer_sig, reader_sig):
    """Committer. Consume the loan and pipe. Any uncertainty is permanent HOLD.

    Return only the independently constructed candidate R1 frame. Even a match
    must subsequently pass the separate protected R1 confirmation and broker.
    """
    transferred = False
    try:
        with closing(peer):
            _require(type(owned_stream) is FileIO and not owned_stream.closed
                     and owned_stream.closefd and callable(now) and type(handoff) is PositiveHandoff)
            channel = _Pipe(peer, config, launch, secret, False)
            scope = config.scope()
            witness = Continuity(config.public_key, exchange)
            _require(witness.lane == "FILE" and witness.public_key == config.public_key)
            expected = handoff.carrier(config.assembly(), authenticated_returned_pin=config.approved.returned_pin)
            _require(ref.original.binding() == config.approved.original_binding)
            with _held(config) as check:
                nonce = os.urandom(32)
                channel.send_bytes(nonce)
                _require(channel.recv_bytes(32) == nonce, "R26_NO_CURRENT_PEER")
                # Stable project + attempt: never key a reservation by a per-launch nonce.
                token = witness.reserve(*scope)
                _require(pin(token), "R26_NO_RESERVATION")
                channel.check()
                check()
                transferred = True
                assembly, carrier = deliver_ordered_once(
                    owned_stream, order=config.order, order_path=config.order_path,
                    floor=config.floor, now=now, peer=channel, approved=config.approved,
                    protected_install=config.protected_install, journal=config.journal,
                    authority_path=config.authority_path, custody_path=config.custody_path,
                    handoff=handoff, ref=ref, artifact=artifact, raw=raw, writer_sig=writer_sig,
                    observer_sig=observer_sig, reader_sig=reader_sig)
                _require(assembly == config.assembly() and carrier == expected and owned_stream.closed)
                joint = _joint(config, ref.original)
                _require(joint == assembly.bundle + sha256(carrier.encode("ascii")).digest())
                channel.send_bytes(joint)
                proof = channel.recv_bytes(64)
                check()
                completion = _commitment(config, joint, proof)
                _require(witness.commit(*scope, token, completion) is True)
                _require(witness.inspect(*scope, completion) is True)
                _require(_joint(config, ref.original) == joint)
                return _frame(config, proof)
    except Hold:
        raise
    except Exception as exc:
        raise Hold("R26_COMMISSION_UNKNOWN_NO_RETRY") from exc
    finally:
        if not transferred and type(owned_stream) is FileIO and owned_stream.closefd and not owned_stream.closed:
            owned_stream.close()


def reconcile(config, original, frame, exchange):
    """Read-only corroboration. No reservation, publication, release or retry."""
    try:
        _require(type(config) is Installation and type(frame) is dict)
        scope = config.scope()
        proof = bytes.fromhex(frame["terminal_proof"] + frame["protected_original_readback"])
        _require(_frame(config, proof) == frame)
        witness = Continuity(config.public_key, exchange)
        _require(witness.lane == "FILE" and witness.public_key == config.public_key)
        with _held(config):
            joint = _joint(config, original)
            _require(witness.inspect(*scope, _commitment(config, joint, proof)) is True)
            _require(joint == _joint(config, original))
        return "CORROBORATED_CANDIDATE_ONLY_NO_RETRY"
    except Exception:
        return "UNKNOWN_NO_RETRY"
