"""FILE terminal proof bridge for an already-admitted, retained R1 lease.

Ports are supplied by a protected deployment, never selected by bytes in
a proof. Start the verifier in its own protected role process, separate
from the E2 committer and original holder. There is no default source,
signing, grant, slot write or retry.
The frozen R1 broker still owns the lease and rechecks its exact frame.
"""
import ctypes
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
from threading import Lock
from typing import Protocol

from file_original_custody import FileAssembly, FileEnrollment, pin
from file_workflow_r1 import Hold
from native_file_ports_r1 import _SODIUM, _pinned_module, _prototype, _windows
from readback_handoff_r1 import _ed25519_verify

_DOMAIN = b"DF.W07.Q03.FILE.R1.PROTECTED_TERMINAL.V1\0"


@dataclass(frozen=True)
class Role:
    identity: bytes
    source: bytes
    key: bytes
    # Digest of the independent original record (not a copy of the frame).
    original: bytes

    def fields(self):
        result = (self.identity, self.source, self.key, self.original)
        if not all(map(pin, result)):
            raise Hold("FILE_TERMINAL_ROLE_UNCONFIGURED")
        return result


@dataclass(frozen=True)
class Cut:
    authority: bytes
    revocation: bytes
    terminal: Role
    readback: Role

    def fields(self):
        if type(self.terminal) is not Role or type(self.readback) is not Role:
            raise Hold("FILE_TERMINAL_ROLE_UNCONFIGURED")
        a, b = self.terminal.fields(), self.readback.fields()
        if (not pin(self.authority) or not pin(self.revocation)
                or any(compare_digest(x, y) for x, y in zip(a, b))):
            raise Hold("FILE_TERMINAL_INDEPENDENCE_UNPROVEN")
        return (self.authority, self.revocation, *a, *b)


@dataclass(frozen=True)
class Proof:
    statement: bytes
    signature: bytes


class TerminalPorts(Protocol):
    def current(self) -> Cut: ...
    def terminal(self) -> Proof: ...
    def readback(self) -> Proof: ...


def statement(assembly: FileAssembly, cut: Cut, readback: bool) -> bytes:
    if type(assembly) is not FileAssembly or type(cut) is not Cut or type(readback) is not bool:
        raise Hold("FILE_TERMINAL_INPUT_UNBOUND")
    e = assembly.enrollment
    if type(e) is not FileEnrollment:
        raise Hold("FILE_TERMINAL_INPUT_UNBOUND")
    e.check()
    pins = (e.attempt, e.generation, e.lease, e.run, e.context,
            assembly.returned_pin, assembly.original_binding, assembly.bundle)
    if not all(map(pin, pins)):
        raise Hold("FILE_TERMINAL_INPUT_UNBOUND")
    scope = b"".join(bytes.fromhex(field) for field in e.broker)
    identity = (e.session, e.begin.to_bytes(8,"big"), e.end.to_bytes(8,"big"),
                e.volume.to_bytes(8,"big"), e.file_id)
    return b"".join((_DOMAIN, b"R" if readback else b"T", scope, *pins,
                     *identity, *cut.fields()))


class TerminalVerifier:
    """One borrowed attempt, no callback selection or slot mutation."""

    def __init__(self, protected_install, approved: Cut, ports: TerminalPorts):
        if type(approved) is not Cut:
            raise Hold("FILE_TERMINAL_CUT_UNCONFIGURED")
        approved.fields()
        k = _windows()
        loaded = _prototype(k, "GetModuleHandleW", ctypes.c_void_p, [ctypes.c_wchar_p])
        if loaded(_SODIUM[0]):
            raise Hold("UNEXPECTED_PRELOADED_VERIFIER_DEPENDENCY")
        self._library = _pinned_module(protected_install, _SODIUM)
        if loaded(_SODIUM[0]) != self._library._handle:
            raise Hold("VERIFIER_DEPENDENCY_MISMATCH")
        self._bind(approved, ports, _ed25519_verify(self._library))

    def _bind(self, approved, ports, verify):
        self._approved = approved
        self._ports = ports
        self._verify = verify
        self._lock = Lock()
        self._spent = False

    def _current(self):
        value = self._ports.current()
        if type(value) is not Cut or value.fields() != self._approved.fields():
            raise Hold("FILE_TERMINAL_CUT_CHANGED")

    def _proof(self, expected, read, key):
        proof = read()
        if (type(proof) is not Proof or type(proof.statement) is not bytes
                or not compare_digest(proof.statement, expected)
                or type(proof.signature) is not bytes or len(proof.signature) != 64
                or self._verify(expected, proof.signature, key) is not True):
            raise Hold("FILE_TERMINAL_PROOF_UNVERIFIED")
        return sha256(expected + proof.signature).digest()

    def _take(self):
        with self._lock:
            if self._spent:
                raise Hold("FILE_TERMINAL_CONSUMED")
            self._spent = True

    def verify_once(self, assembly: FileAssembly) -> dict:
        self._take()
        return self._read_verified(assembly)

    def _read_verified(self, assembly: FileAssembly) -> dict:
        # Consume before any role read. Unknown provider outcome is never retried.
        t = statement(assembly, self._approved, False)
        r = statement(assembly, self._approved, True)
        try:
            self._current()
            terminal = self._proof(t, self._ports.terminal, self._approved.terminal.key)
            receipt = self._proof(r, self._ports.readback, self._approved.readback.key)
            self._current()
        except Hold:
            raise
        except Exception:
            raise Hold("FILE_TERMINAL_PROVIDER_UNKNOWN_NO_RETRY") from None
        return assembly.for_r1(terminal, receipt)

    def confirm_once(self, assembly: FileAssembly, candidate: dict) -> bool:
        """R1 protected verifier port. Do not repair, re-label, or retry."""
        self._take()
        if (type(candidate) is not dict or
                any(type(k) is not str or type(v) is not str for k,v in candidate.items())):
            return False
        try:
            t, r = candidate["terminal_proof"], candidate["protected_original_readback"]
            if len(t)!=64 or len(r)!=64:
                return False
            if candidate != assembly.for_r1(bytes.fromhex(t),bytes.fromhex(r)):
                return False
        except (AttributeError, KeyError, ValueError, Hold):
            return False
        return self._read_verified(assembly) == candidate
