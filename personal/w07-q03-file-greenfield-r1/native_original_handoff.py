"""Read-only Windows original-object handoff. Not observer enrollment or STOP.

The broker must pass a pinned, already authenticated target process HANDLE
with PROCESS_DUP_HANDLE and query rights, not a PID or a client value.
It supplies a still-held original and externally authenticated identity pin.
The receiver owns the delivered handle and must bind it to its exact attempt
and enrollment before reading. A failed delivery is HOLD; no retry.
"""
import ctypes as c
from ctypes import wintypes as w
import os

class FileId(c.Structure):
    _fields_=[("volume",c.c_uint64),("identifier",c.c_ubyte*16)]
class AttrTag(c.Structure):
    _fields_=[("attributes",w.DWORD),("tag",w.DWORD)]
k=c.WinDLL("kernel32.dll",winmode=0x800,use_last_error=True)
def api(name,out,*args):
    fn=getattr(k,name)
    fn.restype,fn.argtypes=out,args
    return fn
def last_error():
    return c.WinError(c.get_last_error())

info=api("GetFileInformationByHandleEx",w.BOOL,w.HANDLE,c.c_int,w.LPVOID,w.DWORD)
kind=api("GetFileType",w.DWORD,w.HANDLE)
reopen=api("ReOpenFile",w.HANDLE,w.HANDLE,w.DWORD,w.DWORD,w.DWORD)
duplicate=api("DuplicateHandle",w.BOOL,w.HANDLE,w.HANDLE,w.HANDLE,c.POINTER(w.HANDLE),w.DWORD,w.BOOL,w.DWORD)
close_handle=api("CloseHandle",w.BOOL,w.HANDLE)
current_process=api("GetCurrentProcess",w.HANDLE)
process_id=api("GetProcessId",w.DWORD,w.HANDLE)
INVALID=c.c_void_p(-1).value
FILE_GENERIC_READ=0x00120089

def inspect_original(handle):
    if os.name!="nt" or c.sizeof(c.c_void_p)!=8 or kind(handle)!=1:
        raise ValueError("expected Windows x64 disk file")
    attrs,identity=AttrTag(),FileId()
    if not info(handle,9,c.byref(attrs),c.sizeof(attrs)):
        raise last_error()
    if attrs.attributes & (0x10|0x400):
        raise ValueError("directory or reparse point")
    if not info(handle,18,c.byref(identity),c.sizeof(identity)):
        raise last_error()
    if not identity.volume or not any(identity.identifier):
        raise ValueError("file identity unavailable")
    return identity.volume,bytes(identity.identifier)

class BasicObject(c.Structure):
    # PUBLIC_OBJECT_BASIC_INFORMATION from winternl.h.
    _fields_=[("attributes",w.ULONG),("granted_access",w.ULONG),
              ("handle_count",w.ULONG),("pointer_count",w.ULONG),("reserved",w.ULONG*10)]

handle_info=api("GetHandleInformation",w.BOOL,w.HANDLE,c.POINTER(w.DWORD))

def inspect_receiving_readonly_original(handle):
    """Require kernel-granted read-only rights on this loan, not the Python mode.

    Never reopens, reads, duplicates or closes the supplied handle. It is a
    veto, not custody, authorization, independent role proof, or lease issuance.
    """
    if type(handle) is not int or not 0 < handle < INVALID:
        raise ValueError("ORIGINAL_LOAN_HANDLE_REQUIRED")
    before=inspect_original(handle)
    try:
        query=c.WinDLL("ntdll.dll",winmode=0x800).NtQueryObject
    except (OSError,AttributeError) as err:
        raise ValueError("ORIGINAL_LOAN_GRANTED_RIGHTS_UNKNOWN") from err
    query.restype=c.c_long
    query.argtypes=(w.HANDLE,c.c_int,w.LPVOID,w.ULONG,c.POINTER(w.ULONG))
    obj=BasicObject()
    length=w.ULONG()
    flags=w.DWORD()
    if (query(handle,0,c.byref(obj),c.sizeof(obj),c.byref(length))!=0
            or length.value!=c.sizeof(obj) or not handle_info(handle,c.byref(flags))):
        raise ValueError("ORIGINAL_LOAN_GRANTED_RIGHTS_UNKNOWN")
    mask=obj.granted_access
    if mask & ~FILE_GENERIC_READ or mask & 0x81 != 0x81 or flags.value & 1:
        raise ValueError("ORIGINAL_LOAN_NOT_READONLY")
    if inspect_original(handle)!=before:
        raise ValueError("ORIGINAL_LOAN_IDENTITY_CHANGED")
    return before

def lend_original_readonly(held_original,target_process,expected):
    """Returns a receiver-local handle number; never usable in the broker."""
    pid=process_id(target_process)
    if not pid or pid==os.getpid():
        raise ValueError("an authenticated separate process is required")
    if inspect_original(held_original)!=expected:
        raise ValueError("wrong retained original")
    # New kernel file object yields a dedicated zero cursor. Do not duplicate
    # the producer's existing file object/cursor or reopen any pathname.
    read_handle=reopen(held_original,FILE_GENERIC_READ,1,0x00200000)
    if not read_handle or read_handle==INVALID:
        raise last_error()
    try:
        if inspect_receiving_readonly_original(read_handle)!=expected or inspect_original(held_original)!=expected:
            raise ValueError("reopened handle did not retain original identity")
        out=w.HANDLE()
        if not duplicate(current_process(),read_handle,target_process,c.byref(out),FILE_GENERIC_READ,False,0):
            raise last_error()
        if not out.value or out.value == INVALID:
            raise OSError("RECEIVER_HANDLE_UNKNOWN_NO_RETRY")
        return out.value
    finally:
        # Even after duplication, never report success if producer cleanup
        # is uncertain. The receiver-local value must not be closed here.
        if not close_handle(read_handle):
            raise OSError("LENDER_READER_CLOSE_UNKNOWN_NO_RETRY") from last_error()
