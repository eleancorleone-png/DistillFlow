"""FILE current authorization/revocation provider for pre-admitted held files.

Never opens a path, issues a grant, edits a journal or supplies a default key.
The caller separately pins a fresh checkpoint/scope and trusted clock. Use in
the isolated verifier role; handles remain owned by that role. A signature or
distinct file ID alone does not establish present authorization or independence.
"""
import ctypes
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
from io import FileIO
import os
import stat
import struct
from threading import Lock

from file_authority_order import pin
from file_terminal_r1 import Cut, FileAssembly, FileEnrollment, TerminalVerifier
from file_workflow_r1 import Hold
from native_file_ports_r1 import _SODIUM, _windows, _prototype, _pinned_module
from readback_handoff_r1 import _ed25519_verify


_MAGIC = b"DFW07FA1"
_WIRE = struct.Struct(">8sB7x32s32s32sQQQ32s")
_PACKET = _WIRE.size + 64


@dataclass(frozen=True)
class SnapshotSource:
    stream: FileIO
    object_id: tuple
    issuer: bytes
    key: bytes
    digest: bytes


def pack_body(role, scope, epoch, challenge, ordinal, not_before, expires, issuer):
    """Purpose-bound canonical Ed25519 message; never signs or issues it."""
    if (type(role) is not int or role not in (1,2)
            or not all(map(pin,(scope,epoch,challenge,issuer)))
            or any(type(n) is not int or not 0<n<2**64
                   for n in (ordinal,not_before,expires)) or not_before>=expires):
        raise Hold("FILE_CURRENT_BODY_INVALID")
    # Role 1 encodes affirmatively current; role 2 encodes unrevoked at same
    # cut. Negative/revoked state is never represented as an affirmative proof.
    return _WIRE.pack(_MAGIC,role,scope,epoch,challenge,ordinal,not_before,expires,issuer)


def scope_pin(enrollment):
    """Exact FILE attempt domain, not a caller-supplied context string alone."""
    if type(enrollment) is not FileEnrollment:
        raise Hold("FILE_CURRENT_ENROLLMENT_SCOPE")
    e=enrollment
    e.check()
    return sha256(b"".join((b"DF.W07.FILE.AUTHORITY.EXACT_SCOPE.R1\0",
        bytes.fromhex("".join(e.broker)), e.attempt,e.generation,e.lease,e.run,
        e.context,e.session,e.begin.to_bytes(8,"big"),e.end.to_bytes(8,"big"),
        e.volume.to_bytes(8,"big"),e.file_id))).digest()

def object_identity(stream):
    """No path lookup. Inspect an already-held regular-file object."""
    if type(stream) is not FileIO or stream.closed or stream.mode!="rb" or stream.writable():
        raise Hold("FILE_CURRENT_READ_ONLY_REQUIRED")
    st=os.fstat(stream.fileno())
    if not stat.S_ISREG(st.st_mode):
        raise Hold("FILE_CURRENT_REGULAR_FILE_REQUIRED")
    if os.name=="nt":
        import msvcrt
        from native_original_handoff import inspect_original
        return inspect_original(msvcrt.get_osfhandle(stream.fileno()))
    return (st.st_dev,st.st_ino)


class AuthoritySnapshot:
    """Validate two exact immutable source snapshots at each use under one lock."""

    def __init__(self, authority, revocation, scope, epoch, challenge, ordinal,
                 terminal_role, readback_role, trusted_clock, protected_install, read_live_heads):
        # Constrain the loader to the pre-admitted pinned installation. Have
        # terminal_verifier() reuse this verifier in the same role process.
        k=_windows()
        loaded=_prototype(k,"GetModuleHandleW",ctypes.c_void_p,[ctypes.c_wchar_p])
        if loaded(_SODIUM[0]):
            raise Hold("UNEXPECTED_PRELOADED_VERIFIER_DEPENDENCY")
        self._library=_pinned_module(protected_install,_SODIUM)
        if loaded(_SODIUM[0])!=self._library._handle:
            raise Hold("VERIFIER_DEPENDENCY_MISMATCH")
        self._bind(authority,revocation,scope,epoch,challenge,ordinal,terminal_role,
                   readback_role,trusted_clock,_ed25519_verify(self._library),read_live_heads)

    def _bind(self, authority, revocation, scope, epoch, challenge, ordinal,
              terminal_role, readback_role, trusted_clock, verify, read_live_heads):
        if (type(authority) is not SnapshotSource or type(revocation) is not SnapshotSource
                or not callable(trusted_clock) or not callable(verify)
                or not callable(read_live_heads)):
            raise Hold("FILE_CURRENT_SOURCE_UNCONFIGURED")
        for row in (authority,revocation):
            if not all(map(pin,(row.issuer,row.key,row.digest))) or type(row.object_id) is not tuple:
                raise Hold("FILE_CURRENT_SOURCE_UNCONFIGURED")
        if (authority.stream is revocation.stream or authority.object_id==revocation.object_id
                or authority.issuer==revocation.issuer or authority.key==revocation.key
                or authority.digest==revocation.digest):
            raise Hold("FILE_CURRENT_SOURCE_NOT_DISTINCT")
        pack_body(1,scope,epoch,challenge,ordinal,1,2,authority.issuer)
        self._scope=scope,epoch,challenge,ordinal
        self._sources=authority,revocation
        self._clock=trusted_clock
        self._verify=verify
        self._live=read_live_heads
        self._expected_heads=(*self._scope,authority.digest,revocation.digest)
        self._approved=Cut(authority.digest,revocation.digest,terminal_role,readback_role)
        self._approved.fields()
        if (len({authority.issuer,revocation.issuer,terminal_role.identity,readback_role.identity})!=4
                or len({authority.key,revocation.key,terminal_role.key,readback_role.key})!=4):
            raise Hold("FILE_CURRENT_SOURCE_NOT_DISTINCT")
        self._guard=Lock()
        self._closed=False
        self._last_time=0
        self._issued=False

    @property
    def admitted_cut(self):
        return self._approved

    @property
    def source_ids(self):
        return tuple(s.object_id for s in self._sources)

    def _now(self):
        now=self._clock()
        if type(now) is not int or not 0<now<2**64 or now<self._last_time:
            raise Hold("FILE_CURRENT_CLOCK_UNCERTAIN")
        self._last_time=now
        return now

    def _heads(self):
        # Retained old handles cannot reveal replacement of their names by
        # a newer head. Query the separately verified live head provider.
        value=self._live()
        if (type(value) is not tuple or len(value)!=6 or
                any(type(a) is not type(b) for a,b in zip(value,self._expected_heads)) or
                value!=self._expected_heads):
            raise Hold("FILE_CURRENT_LIVE_HEAD_CHANGED")

    def _read(self, role, current):
        stream=current.stream
        if object_identity(stream)!=current.object_id or os.fstat(stream.fileno()).st_size!=_PACKET:
            raise Hold("FILE_CURRENT_OBJECT_DRIFT")
        cursor=stream.tell()
        try:
            stream.seek(0)
            packet=stream.read(_PACKET+1)
            if (type(packet) is not bytes or len(packet)!=_PACKET or
                    stream.tell()!=_PACKET or stream.read(1)!=b""
                    or object_identity(stream)!=current.object_id):
                raise Hold("FILE_CURRENT_OBJECT_DRIFT")
        finally:
            stream.seek(cursor)
        if not compare_digest(sha256(packet).digest(),current.digest):
            raise Hold("FILE_CURRENT_CHECKPOINT_DRIFT")
        body,sig=packet[:-64],packet[-64:]
        _,_,_,_,_,_,begin,end,_=_WIRE.unpack(body)
        expected=pack_body(role,*self._scope,begin,end,current.issuer)
        if not compare_digest(body,expected) or self._verify(body,sig,current.key) is not True:
            raise Hold("FILE_CURRENT_SIGNATURE_OR_SCOPE")
        return begin,end

    def current(self):
        with self._guard:
            if self._closed:
                raise Hold("FILE_CURRENT_PROVIDER_HELD")
            try:
                before=self._now()
                self._heads()
                # Open-file identity must match the pre-admitted pins before
                # either record is read. This also rejects aliased handles.
                if tuple(object_identity(s.stream) for s in self._sources)!=tuple(
                        s.object_id for s in self._sources):
                    raise Hold("FILE_CURRENT_OBJECT_DRIFT")
                windows=[self._read(i,s) for i,s in enumerate(self._sources,1)]
                self._heads()
                after=self._now()
                if any(not lo<=before<=after<hi for lo,hi in windows):
                    raise Hold("FILE_CURRENT_WINDOW_UNVERIFIED")
                return self._approved
            except Hold:
                self._closed=True
                raise
            except Exception:
                self._closed=True
                raise Hold("FILE_CURRENT_PROVIDER_UNKNOWN_NO_RETRY") from None

    def terminal_verifier(self, original_proof_ports):
        """Compose R8 R1 verifier with these current sources; no duplicate DLL."""
        with self._guard:
            if self._closed or self._issued:
                raise Hold("FILE_CURRENT_PROVIDER_HELD")
            self._issued=True
        class Ports:
            def current(inner):
                return self.current()
            def terminal(inner):
                return original_proof_ports.terminal()
            def readback(inner):
                return original_proof_ports.readback()
        class ScopedTerminal(TerminalVerifier):
            def _read_verified(inner,assembly):
                if (type(assembly) is not FileAssembly or
                        not compare_digest(scope_pin(assembly.enrollment),self._scope[0])):
                    raise Hold("FILE_CURRENT_ENROLLMENT_SCOPE")
                if (not callable(getattr(original_proof_ports,"terminal",None)) or
                        not callable(getattr(original_proof_ports,"readback",None))):
                    raise Hold("FILE_TERMINAL_PORT_UNCONFIGURED")
                return super()._read_verified(assembly)
        verifier=object.__new__(ScopedTerminal)
        verifier._bind(self._approved,Ports(),self._verify)
        return verifier
