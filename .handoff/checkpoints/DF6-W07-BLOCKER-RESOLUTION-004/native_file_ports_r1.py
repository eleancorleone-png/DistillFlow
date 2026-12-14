"""Windows-only adapter for the exact BR002 DLL ABIs and BR003 workflows.

No account, trust root, file open, registry action, collection, or privilege
change is performed here. An admitted keeper supplies existing handles;
the installed DLL directory must be protected by the commissioned launcher.
Hash and loaded-path checks do not protect a directory writable by an attacker.
"""
from __future__ import annotations
import ctypes as c
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path

from file_workflow_r1 import Custody, CurrentQuery, Hold, finish_current, publish_once

_SEAL = ("file_archive_seal_r1.dll", "e34afc1a0994f1d0f6bb2a8801359223b344aae08baf862ec6f33ca88182ac3d")
_READ = ("file_archive_readback_r1.dll", "a6f8a6d135c20e6acb00cd48cdb51113ec5258f6e97cce90cd8aebfe11a83a5c")
_CURRENT = ("file_current_r1.dll", "af58b5562aada5652d43c98c20992e4578b743d0add6f06689b427366b75c862")
_SODIUM = ("libsodium.dll", "cf020c31eb50f0979b040e2711adc59a50ac1a4873ab6bbae44e3f0a1869c5e9")
_SYS32 = 0x800
_B16 = c.c_ubyte*16
_B32 = c.c_ubyte*32


class _FileId(c.Structure):
    _fields_ = [("volume",c.c_uint64),("id",_B16)]


class _ArchivePin(c.Structure):
    _fields_ = [("object",_FileId),("count",c.c_uint32),("digest",_B32)]


class _CurrentPin(c.Structure):
    _fields_ = [(name,_B32) for name in
        ("key","ticket","attempt","generation","scope","challenge","epoch")] + [
        ("floor",c.c_uint64),("time",c.c_uint64)]


def _prototype(dll, name, out, args):
    fn = getattr(dll, name)
    fn.restype, fn.argtypes = out, args
    return fn


def _windows():
    if os.name != "nt" or (c.sizeof(c.c_void_p),c.sizeof(_FileId),
                           c.sizeof(_ArchivePin),c.sizeof(_CurrentPin)) != (8,24,64,240):
        raise Hold("WINDOWS_AMD64_ABI_REQUIRED")
    return c.WinDLL("kernel32.dll",winmode=_SYS32,use_last_error=True)


def _pinned_module(root, reference):
    k = _windows()
    d = Path(root)
    if not d.is_absolute() or d.resolve(strict=True) != d:
        raise Hold("EXACT_APPROVED_INSTALL_DIRECTORY_REQUIRED")
    file, expected = reference
    p = d/file
    if p.resolve(strict=True) != p or hashlib.sha256(p.read_bytes()).hexdigest() != expected:
        raise Hold("COMPONENT_PIN_MISMATCH")
    dll = c.WinDLL(str(p),winmode=_SYS32,use_last_error=True)
    name = c.create_unicode_buffer(32768)
    get_name=_prototype(k,"GetModuleFileNameW",c.c_uint32,
                        [c.c_void_p,c.c_wchar_p,c.c_uint32])
    n=get_name(dll._handle,name,len(name))
    if not 0<n<len(name) or Path(name.value)!=p or (
            hashlib.sha256(p.read_bytes()).hexdigest()!=expected):
        raise Hold("LOADED_MODULE_MISMATCH")
    return dll


def _handle(h):
    if type(h) is not int or not 0 < h < (1<<64)-1:
        raise Hold("EXISTING_AUTHORIZED_HANDLE_REQUIRED")
    return h


@dataclass(frozen=True)
class ReceiptArtifact:
    """Receipt object, not the original ETL file or its provenance."""
    volume: int
    file_id: bytes
    count: int
    digest: bytes

    def _struct(self):
        if type(self.volume) is not int or not 0 < self.volume < (1<<64) or \
           type(self.file_id) is not bytes or len(self.file_id)!=16 or not any(self.file_id) or \
           type(self.count) is not int or not 0 < self.count <= 4*1024*1024 or \
           type(self.digest) is not bytes or len(self.digest)!=32 or not any(self.digest):
            raise Hold("BAD_RECEIPT_ARTIFACT")
        return _ArchivePin(_FileId(self.volume,_B16.from_buffer_copy(self.file_id)),
                           self.count,_B32.from_buffer_copy(self.digest))

    def object_pin(self):
        self._struct()
        return hashlib.sha256(b"DF.W07.FILE.RECEIPT_OBJECT.R1\0"+
                              self.volume.to_bytes(8,"little")+self.file_id).digest()


def _match(binding, artifact):
    if (binding.object_pin,binding.payload_pin)!=(artifact.object_pin(),artifact.digest):
        raise Hold("RECEIPT_ARTIFACT_NOT_RESERVED")


class WriterPort:
    """Load only the writer image; leave owned handle closure to keeper."""
    def __init__(self, protected_install):
        self._dll=_pinned_module(protected_install,_SEAL)
        self._seal=_prototype(self._dll,"df_file_archive_seal_r1",c.c_uint32,
                              [c.c_void_p,c.POINTER(_ArchivePin),c.c_void_p])

    def publish(self, journal, binding: Custody, artifact, held_writer: int, raw: bytes):
        _match(binding,artifact)
        h=_handle(held_writer)
        p=artifact._struct()
        if type(raw) is not bytes or len(raw)!=artifact.count:
            raise Hold("WRONG_RECEIPT_LENGTH")
        buf=c.create_string_buffer(raw,len(raw))
        return publish_once(journal,binding,raw,lambda b,data:self._seal(h,c.byref(p),buf))


class ReadbackPort:
    """Load only reader image, never writer or state DB. BORROW handle only."""
    def __init__(self, protected_install):
        self._dll=_pinned_module(protected_install,_READ)
        self._read=_prototype(self._dll,"df_file_archive_readback_r1",c.c_uint32,
                              [c.c_void_p,c.POINTER(_ArchivePin),c.c_void_p,c.c_uint32])

    def read_exact(self, binding: Custody, artifact, held_reader: int):
        _match(binding,artifact)
        h=_handle(held_reader)
        p=artifact._struct()
        buf=(c.c_ubyte*artifact.count)()
        try:
            if self._read(h,c.byref(p),buf,artifact.count)!=4:
                raise Hold("NATIVE_READBACK_NOT_MATCHED")
            raw=bytes(buf)
            if hashlib.sha256(raw).digest()!=binding.payload_pin:
                raise Hold("READBACK_BYTES_MISMATCH")
            return raw
        finally:
            c.memset(buf,0,len(buf))


class CurrentPort:
    """The external current-source system, key and freshly verified cut are
    required inputs. This never signs, requests authority, or grants access.
    """
    def __init__(self, protected_install):
        k=_windows()
        existing=_prototype(k,"GetModuleHandleW",c.c_void_p,[c.c_wchar_p])
        if existing(_SODIUM[0]):
            raise Hold("UNEXPECTED_PRELOADED_VERIFIER_DEPENDENCY")
        self._sodium=_pinned_module(protected_install,_SODIUM)
        self._dll=_pinned_module(protected_install,_CURRENT)
        if existing(_SODIUM[0])!=self._sodium._handle:
            raise Hold("VERIFIER_DEPENDENCY_MISMATCH")
        self._verify=_prototype(self._dll,"df_file_verify_current_r1",c.c_uint32,
                                 [c.POINTER(_CurrentPin),c.c_void_p,c.c_size_t,
                                  c.c_void_p,c.c_size_t])

    def finish(self, journal, query: CurrentQuery, independent_cut, body, signature,
               approved_public_key, trusted_now_ms):
        if type(approved_public_key) is not bytes or len(approved_public_key)!=32 or \
           not any(approved_public_key) or type(trusted_now_ms) is not int or \
           not 0<trusted_now_ms<2**64:
            raise Hold("CURRENT_SOURCE_KEY_OR_CLOCK_NOT_CONFIGURED")
        def verify(q,body,sig):
            fields=(approved_public_key,q.ticket,q.attempt,q.generation,q.cut.scope,
                    q.challenge,q.cut.epoch)
            pin=_CurrentPin(*(_B32.from_buffer_copy(x) for x in fields),
                            q.cut.ordinal,trusted_now_ms)
            return self._verify(c.byref(pin),c.create_string_buffer(body),len(body),
                                c.create_string_buffer(sig),len(sig))
        return finish_current(journal,query,independent_cut,body,signature,verify)
