import ctypes as c
from ctypes import wintypes as w
import json,sys
k=c.WinDLL('kernel32',use_last_error=True)
create=k.CreateFileW
create.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,w.LPVOID,w.DWORD,w.DWORD,w.HANDLE]
create.restype=w.HANDLE
meta=k.GetFileInformationByHandleEx
meta.argtypes=[w.HANDLE,c.c_int,w.LPVOID,w.DWORD]
meta.restype=w.BOOL
size=k.GetFileSizeEx
size.argtypes=[w.HANDLE,c.POINTER(c.c_longlong)];size.restype=w.BOOL
seek=k.SetFilePointerEx
seek.argtypes=[w.HANDLE,c.c_longlong,c.POINTER(c.c_longlong),w.DWORD]
seek.restype=w.BOOL
read=k.ReadFile
read.argtypes=[w.HANDLE,w.LPVOID,w.DWORD,c.POINTER(w.DWORD),w.LPVOID]
read.restype=w.BOOL
close=k.CloseHandle
close.argtypes=[w.HANDLE];close.restype=w.BOOL
if len(sys.argv)!=5 or sys.argv[2]!='PERSONAL_DIAGNOSTIC_NO_ETW': raise SystemExit(31)
import re
if not re.fullmatch('[0-9a-f]{16}',sys.argv[3]) or not re.fullmatch('[0-9a-f]{32}',sys.argv[4]): raise SystemExit(41)
expected=(int(sys.argv[3],16),bytes.fromhex(sys.argv[4]))
class FileIdInfo(c.Structure):
    _fields_=[('volume',c.c_uint64),('id',c.c_ubyte*16)]
def held_id():
    i=FileIdInfo()
    if not meta(h,18,c.byref(i),c.sizeof(i)): raise SystemExit(42)
    return (i.volume,bytes(i.id))
h=create(sys.argv[1],0x80000000,1,None,3,0x00200000,None)
if not h or h==c.c_void_p(-1).value: raise SystemExit(32)
done=None
try:
    tag=(w.DWORD*2)()
    n=c.c_longlong()
    if not meta(h,9,tag,c.sizeof(tag)) or tag[0] & (0x10|0x400): raise SystemExit(33)
    if not size(h,c.byref(n)) or n.value!=4096: raise SystemExit(34)
    if held_id()!=expected: raise SystemExit(43)
    offset=c.c_longlong()
    if not seek(h,3072,c.byref(offset),0) or offset.value!=3072: raise SystemExit(39)
    buf=c.create_string_buffer(8192);got=w.DWORD()
    if not read(h,buf,8192,c.byref(got),None): raise SystemExit(35)
    after=c.c_longlong()
    if not size(h,c.byref(after)) or after.value!=4096 or got.value!=1024: raise SystemExit(36)
    if held_id()!=expected: raise SystemExit(44)
    if buf.raw[:1024]!=bytes(1024): raise SystemExit(40)
    done={'offset':3072,'readfile_calls':1,'requested_bytes':8192,'returned_bytes':got.value,'same_held_handle':True,
          'size_unchanged':True,'returned_raw_content':False,'native_etw':'not_run'}
finally:
    if not close(h): raise SystemExit(37)
if not done: raise SystemExit(38)
done['close_handle_ok']=True
print(json.dumps(done,sort_keys=True))
