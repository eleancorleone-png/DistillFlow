import ctypes as c
from ctypes import wintypes as w
import json, pathlib, hashlib, sys

k=c.WinDLL('kernel32.dll', winmode=0x800, use_last_error=True)
def bind(name, rest, params):
    f=getattr(k,name);f.restype=rest;f.argtypes=params;return f
open_file=bind('CreateFileW',w.HANDLE,[w.LPCWSTR,w.DWORD,w.DWORD,c.c_void_p,w.DWORD,w.DWORD,w.HANDLE])
reopen=bind('ReOpenFile',w.HANDLE,[w.HANDLE,w.DWORD,w.DWORD,w.DWORD])
close=bind('CloseHandle',w.BOOL,[w.HANDLE])
info=bind('GetFileInformationByHandleEx',w.BOOL,[w.HANDLE,c.c_int,c.c_void_p,w.DWORD])
read=bind('ReadFile',w.BOOL,[w.HANDLE,c.c_void_p,w.DWORD,c.POINTER(w.DWORD),c.c_void_p])
write=bind('WriteFile',w.BOOL,[w.HANDLE,c.c_void_p,w.DWORD,c.POINTER(w.DWORD),c.c_void_p])
flush=bind('FlushFileBuffers',w.BOOL,[w.HANDLE])
bad=c.c_void_p(-1).value
writer=anchor=reader=bad
data=b'Q03 same-object Windows sharing probe only.'
class FileId(c.Structure):
    _fields_=[('volume',c.c_uint64),('identifier',c.c_ubyte*16)]
def validate(value):
    if value is None or value==bad:raise c.WinError(c.get_last_error())
    return value
def require(value):
    if not value: raise c.WinError(c.get_last_error())
def identity(h):
    x=FileId()
    require(info(h,18,c.byref(x),c.sizeof(x)))
    if not x.volume or not any(x.identifier):raise RuntimeError("empty original identity")
    return x.volume,bytes(x.identifier)
def denied(h):
    err=c.get_last_error()
    if h is not None and h!=bad:
        close(h)
        raise RuntimeError("incompatible open unexpectedly succeeded")
    if err!=32:raise RuntimeError(f"expected sharing violation, got {err}")
    return err
path=str(pathlib.Path(sys.argv[1]).resolve(strict=True)/'synthetic-kernel-share.bin')
write_access,read_access=0x40000000,0x80000000
attributes,share_read,share_write,open_reparse=0x80,1,2,0x00200000
try:
    writer=validate(open_file(path,write_access,share_read|share_write,None,1,open_reparse,None))
    n=w.DWORD()
    require(write(writer,c.create_string_buffer(data),len(data),c.byref(n),None))
    if n.value!=len(data):raise RuntimeError("short write")
    require(flush(writer))
    anchor=validate(open_file(path,attributes,share_read|share_write,None,3,open_reparse,None))
    pin=identity(anchor)
    pre=denied(reopen(anchor,read_access,share_read,open_reparse))
    closing,writer=writer,bad
    require(close(closing))
    reader=validate(reopen(anchor,read_access,share_read,open_reparse))
    if reader==anchor or pin!=identity(anchor) or pin!=identity(reader):
        raise RuntimeError("expected two distinct handles of the same file")
    overlap=denied(open_file(path,write_access,share_read|share_write,None,3,open_reparse,None))
    buf=c.create_string_buffer(len(data)+1)
    require(read(reader,buf,len(buf),c.byref(n),None))
    if n.value!=len(data) or buf.raw[:n.value]!=data:raise RuntimeError("byte verification failed")
    require(read(reader,buf,len(buf),c.byref(n),None))
    if n.value:raise RuntimeError("unstable EOF")
    if pin!=identity(reader) or pin!=identity(anchor):raise RuntimeError("terminal identity changed")
finally:
    for handle in (reader,anchor,writer):
        if handle!=bad:require(close(handle))
print(json.dumps({'scope':'Windows kernel synthetic sharing only; used no ETW or trust endpoints', 'pre_terminal_reopen_denied_win32':pre,'post_terminal_reopen_same_volume_and_file_id':True,'distinct_anchor_and_reader_handles':True,'overlapping_writer_denied_win32':overlap,'post_terminal_read_match_and_eof':True,'sha256':hashlib.sha256(data).hexdigest(),'etw_started':False,'stop_called':False},sort_keys=True))

