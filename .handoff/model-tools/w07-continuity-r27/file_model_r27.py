"""TEST ONLY. Stand in for missing FILE imports, role pipe and ordered effects.

Run in the isolated test interpreter. Never put this harness on a deployment
import path. The pinned FILE functions, Installation, _held, _joint, _frame,
_commitment, Continuity client and respond all run unchanged.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import state_continuity_r26 as protocol


def pin(n):
    return bytes([n]) * 32


def substitute(name, **members):
    assert name not in sys.modules
    mod = ModuleType(name)
    vars(mod).update(members)
    sys.modules[name] = mod


@dataclass(frozen=True)
class Enrollment:
    attempt: bytes


@dataclass(frozen=True)
class Admission:
    enrollment: Enrollment
    returned_pin: bytes = pin(11)
    original_binding: bytes = pin(12)


@dataclass(frozen=True)
class Assembly:
    enrollment: Enrollment
    returned: bytes
    original: bytes
    bundle: bytes

    def for_r1(self, terminal, readback):
        return dict(lane="Q03_FILE", bundle=self.bundle.hex(),
                    terminal_proof=terminal.hex(), protected_original_readback=readback.hex())


class Handoff:
    def carrier(self, assembly, *, authenticated_returned_pin):
        assert assembly.returned == authenticated_returned_pin
        return assembly.bundle.hex()


def store_id(path):
    return sha256(str(path).encode()).digest()


@dataclass(frozen=True)
class Order:
    store: bytes

    def binding(self, a):
        return sha256(self.store + a.enrollment.attempt + a.original_binding + a.returned_pin).digest()


class Peer:
    def __init__(self):
        self.closed = False
        self.sent = []

    def close(self):
        self.closed = True

    def check(self):
        assert not self.closed

    def send_bytes(self, data):
        self.check()
        self.sent.append(data)

    def recv_bytes(self, n):
        self.check()
        assert len(self.sent[-1]) == n
        return self.sent[-1] if n == 32 else pin(41) + pin(42)


def inspect(path, order, floor, approved, original, journal):
    if path.read_bytes() == journal.read_bytes() == approved.enrollment.attempt:
        return "ORDERED_LOCAL_NO_RETRY", pin(15), sha256(pin(15).hex().encode()).digest()
    return "UNKNOWN", None, None


class LocalHold(Exception):
    pass


def install():
    substitute("file_authority_order", pin=protocol._pin, tick=lambda x: type(x) is int)
    substitute("file_authority_snapshot", AuthoritySnapshot=object, scope_pin=None)
    substitute("file_custody_readback", HeldCustody=object)
    substitute("file_delivery_r24", Admission=Admission, Hold=LocalHold, _path=lambda path: path)
    substitute("file_ordered_delivery_r25", Order=Order, deliver_ordered_once=deliver,
               inspect_ordered=inspect, order_store_id=store_id, serve_current_once=None)
    substitute("file_original_custody", FileAssembly=Assembly)
    substitute("file_positive_r15", PositiveHandoff=Handoff)
    substitute("held_reader_r25", _pins=None)
    substitute("role_rights_r21", TokenPin=object, current_token_pin=None)
    import file_commission_r26 as file
    file._Pipe = lambda peer, *args: peer
    return file


ORIGINAL = b"isolated synthetic original"


class Application:
    def __init__(self, home, key, ticket=pin(10)):
        self.home = Path(home)
        self.original = self.home / "original.bin"
        self.stores = tuple(self.home / name for name in ("order", "journal", "authority", "custody"))
        self.reads = 0
        self.cfg = file.Installation(pin(14), key, self.home, *self.stores,
                                     tuple(map(store_id, self.stores)), 1,
                                     Order(store_id(self.stores[0])), Admission(Enrollment(ticket)),
                                     pin(15), pin(16))
        self.inputs = dict(launch=None, secret=pin(13), now=lambda: 10, handoff=Handoff(),
                           ref=SimpleNamespace(original=SimpleNamespace(binding=lambda: pin(12))),
                           artifact=self, raw=None, writer_sig=None, observer_sig=None, reader_sig=None)

    def initialize(self):
        self.home.mkdir()
        self.original.write_bytes(ORIGINAL)
        for store in self.stores:
            store.write_bytes(b"initial")

    def snapshot(self):
        return tuple(path.read_bytes() for path in self.stores)

    def restore(self, prior, count=4):
        for path, data in zip(self.stores[:count], prior):
            path.write_bytes(data)


def deliver(loan, *, approved, artifact, **kwargs):
    # Count entry into the consuming gate and make the read observable via a
    # duplicate file descriptor. Local effects are intentionally reversible.
    with loan:
        artifact.reads += 1
        assert loan.read() == ORIGINAL
        for path in artifact.stores:
            path.write_bytes(approved.enrollment.attempt)
    assembly = Assembly(approved.enrollment, approved.returned_pin, approved.original_binding, pin(15))
    return assembly, pin(15).hex()


file = install()
