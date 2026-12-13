import ctypes as C, json, sys, time, uuid
from ctypes import wintypes as W
K=C.WinDLL('kernel32',use_last_error=True)
A=C.WinDLL('advapi32',use_last_error=True)
P=C.c_void_p
D=W.DWORD
B=W.BOOL
H=W.HANDLE
U=C.c_size_t
class SA(C.Structure):
    _fields_=[('length',D),('descriptor',P),('inherited',B)]
class OV(C.Structure):
    _fields_=[('internal',U),('internal_high',U),('offset',D),('offset_high',D),('event',H)]
def setup(lib,n,result,params):
    f=getattr(lib,n); f.restype=result; f.argtypes=params; return f
proc=setup(K,'GetCurrentProcess',H,[])
open_token=setup(A,'OpenProcessToken',B,[H,D,C.POINTER(H)])
token_info=setup(A,'GetTokenInformation',B,[H,C.c_int,P,D,C.POINTER(D)])
sid_text=setup(A,'ConvertSidToStringSidW',B,[P,C.POINTER(P)])
make_sd=setup(A,'ConvertStringSecurityDescriptorToSecurityDescriptorW',B,[W.LPCWSTR,D,C.POINTER(P),C.POINTER(D)])
free=setup(K,'LocalFree',P,[P])
new_pipe=setup(K,'CreateNamedPipeW',H,[W.LPCWSTR,D,D,D,D,D,D,C.POINTER(SA)])
open_pipe=setup(K,'CreateFileW',H,[W.LPCWSTR,D,D,P,D,D,H])
connect=setup(K,'ConnectNamedPipe',B,[H,C.POINTER(OV)])
state=setup(K,'GetNamedPipeHandleStateW',B,[H,C.POINTER(D),P,P,P,P,D])
event=setup(K,'CreateEventW',H,[P,B,B,W.LPCWSTR])
wait=setup(K,'GetOverlappedResultEx',B,[H,C.POINTER(OV),C.POINTER(D),D,B])
close=setup(K,'CloseHandle',B,[H])
cancel=setup(K,'CancelIoEx',B,[H,C.POINTER(OV)])
read=setup(K,'ReadFile',B,[H,P,D,P,C.POINTER(OV)])
write=setup(K,'WriteFile',B,[H,P,D,P,C.POINTER(OV)])
disconnect=setup(K,'DisconnectNamedPipe',B,[H])
handles=[]; ops=[]; server=None; ptr=P(); sd=P()
end=0
phase='security'
BAD=H(-1).value
def fail():
    raise OSError(C.get_last_error(),phase)
def h(v):
    if not v or v==BAD: fail()
    handles.append(v);return v
def ov(handle,buf=None):
    o=OV();o.event=h(event(None,1,0,None));ops.append((handle,o,buf));return o
def result(handle,o):
    m=int((end-time.monotonic())*1000)
    if m<=0: raise TimeoutError(phase)
    n=D()
    if not wait(handle,C.byref(o),C.byref(n),m,0): fail()
    return n.value
def io(func,handle,buffer,n):
    o=ov(handle,buffer)
    if not func(handle,buffer,n,None,C.byref(o)) and C.get_last_error()!=997: fail()
    return result(handle,o)
try:
    token=H()
    if not open_token(proc(),8,C.byref(token)): fail()
    h(token.value)
    n=D()
    if token_info(token,1,None,0,C.byref(n)) or C.get_last_error()!=122 or not (16<=n.value<=4096): fail()
    buf=C.create_string_buffer(n.value)
    if not token_info(token,1,buf,n,C.byref(n)): fail()
    sid=C.cast(buf,C.POINTER(P))[0]
    if not sid_text(sid,C.byref(ptr)): fail()
    s=C.wstring_at(ptr.value)
    if not s.startswith('S-1-') or not all(ch.isdigit() or ch in 'S-' for ch in s): raise ValueError(phase)
    if not make_sd('D:P(A;;GA;;;'+s+')',1,C.byref(sd),None): fail()
    sa=SA(C.sizeof(SA),sd.value,0)
    name=r'\\.\pipe\DistillFlow.NC05.R2.ReadWriteProof.'+uuid.uuid4().hex
    end=time.monotonic()+2.0
    phase='server'
    server=h(new_pipe(name,3|0x00080000|0x40000000,4|2|8,1,512,512,0,C.byref(sa)))
    phase='connect_start'
    co=ov(server)
    connected=bool(connect(server,C.byref(co)))
    err=0 if connected else C.get_last_error()
    if not connected and err not in (997,535): fail()
    phase='client_narrow_open'
    # GENERIC_READ | FILE_WRITE_DATA; OPEN_EXISTING; overlapped and SecurityIdentification.
    client=h(open_pipe(name,0x80000002,0,None,3,0x40000000|0x00100000|0x00010000,None))
    phase='connect_complete'
    if err==997: result(server,co)
    phase='client_default_byte_read'
    mode=D()
    if not state(client,C.byref(mode),None,None,None,None,0): fail()
    if mode.value & 2: raise ValueError(phase)
    req=b'NC05REQ1'+b'\xa5'*160
    phase='one_client_write'
    if io(write,client,C.create_string_buffer(req),168)!=168: raise ValueError(phase)
    phase='server_message_read'
    rec=C.create_string_buffer(169)
    if io(read,server,rec,169)!=168 or rec.raw[:168]!=req: raise ValueError(phase)
    phase='one_server_reply'
    if io(write,server,C.create_string_buffer(b'NC05ACK1'),8)!=8: raise ValueError(phase)
    phase='one_client_read'
    rep=C.create_string_buffer(9)
    if io(read,client,rep,9)!=8 or rep.raw[:8]!=b'NC05ACK1': raise ValueError(phase)
    print(json.dumps({'status':'actual_native_same_principal_synthetic_transport','request_bytes':168,'reply_bytes':8,'client_requested_access':'0x80000002','default_byte_mode_only':True,'remote_rejected_by_flags':True,'bounded_budget_ms':2000,'actual_distinct_roles':False,'production_provider':False,'authority_or_fixture':False}))
except Exception as e:
    print(json.dumps({'status':'HOLD','phase':phase,'win32':getattr(e,'errno',None),'error_type':type(e).__name__}))
    sys.exit(2)
finally:
    for handle,o,buf in ops:
        cancel(handle,C.byref(o))
    if server and server!=BAD:
        disconnect(server)
    for handle in reversed(handles):
        close(handle)
    if sd.value: free(sd)
    if ptr.value: free(ptr)
