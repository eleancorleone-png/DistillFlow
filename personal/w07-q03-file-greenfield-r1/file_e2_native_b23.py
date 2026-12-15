"""Versioned native original-read provider for the existing retained E2 route.

Provision only from an independently approved immutable installation and
scope-current authority provider. This interface is not an authority source.
"""
import ctypes as c
from enum import IntEnum
import re
from threading import Lock
import msvcrt

from file_workflow_r1 import Hold
from native_file_ports_r1 import _pinned_module
from native_original_handoff import inspect_receiving_readonly_original

MODULE = "df_file_e2_b23.dll"
CALLBACK = c.CFUNCTYPE(c.c_int, c.c_uint, c.c_void_p, c.c_uint)

class Current(IntEnum):
    HOLD = 0
    VERIFIED_CURRENT_WITH_EFFECT_ORDER = 1

def _context_pins(value):
    return (type(value) is tuple and len(value)==3 and
            all(type(pin) is bytes and len(pin)==32 and any(pin) for pin in value))


class NativeE2B23:
    def __init__(self, protected_install, approved_dll_sha256, approved_run_context, authority):
        if (type(approved_dll_sha256) is not str or
                not re.fullmatch(r"[0-9a-f]{64}",approved_dll_sha256) or
                not _context_pins(approved_run_context) or not callable(authority)):
            raise Hold("E2_B23_UNCONFIGURED")
        self._module = _pinned_module(protected_install, (MODULE,approved_dll_sha256))
        try:
            self._fn = self._module.df_file_e2_observe_b23
        except AttributeError as exc:
            raise Hold("E2_B23_EXPORT_MISMATCH") from exc
        self._fn.argtypes = (c.c_void_p,c.c_void_p,c.c_uint,CALLBACK)
        self._fn.restype = c.c_int
        self._authority = authority
        self._context = approved_run_context
        self._once = Lock()
        self._used = False

    def consume(self, fd, attempt, generation, lease, original, context):
        with self._once:
            if self._used:
                raise Hold("E2_B23_PROVIDED_INSTANCE_SPENT")
            self._used = True
        if not _context_pins(context) or context!=self._context:
            raise Hold("E2_B23_R3_RUN_CONTEXT_MISMATCH")
        fields=(attempt,generation,lease)
        if any(type(x) is not bytes or len(x)!=32 or not any(x) for x in fields):
            raise Hold("E2_B23_MALFORMED_E2_SCOPE")
        plan=b"".join(fields)+original.file_id+original.volume.to_bytes(8,"big")+original.count.to_bytes(8,"big")+original.digest
        if len(plan)!=160:
            raise Hold("E2_B23_BAD_PLAN")
        h=msvcrt.get_osfhandle(fd)
        if inspect_receiving_readonly_original(h)!=(original.volume,original.file_id):
            raise Hold("E2_B23_BAD_LOAN")
        phase=0
        denied=False
        @CALLBACK
        def current(which, address, count):
            nonlocal phase,denied
            try:
                if denied or which!=phase or phase>=3 or count!=len(plan) or not address:
                    denied=True
                    return 0
                received=c.string_at(address,count)
                if received!=plan or self._authority(which,received,self._context) is not Current.VERIFIED_CURRENT_WITH_EFFECT_ORDER:
                    denied=True
                    return 0
                phase+=1
                return 1
            except BaseException:
                denied=True
                return 0
        wire=c.create_string_buffer(plan)
        if self._fn(h,wire,len(plan),current)!=1 or denied or phase!=3:
            raise Hold("E2_B23_READ_OR_CURRENT_PROOF_UNKNOWN")
