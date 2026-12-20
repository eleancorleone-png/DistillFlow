"""One hosted synthetic first-byte probe. No real input or product dependency."""
import ctypes as c
from ctypes import wintypes as w
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import struct
import sys

REF = "refs/heads/work/w11-local-first-byte-custody-136"
PIN = "630dcd2966c4336691125448bbb25b4ff412a49c732db2c8abc1b8581bd710dd"
QUERY = 0x8
READ_CONTROL = 0x20000
DATA_RIGHTS = 0x100083  # SYNCHRONIZE + READ_DATA + WRITE_DATA + READ_ATTRIBUTES; no CREATE_PIPE_INSTANCE.
INVALID = c.c_void_p(-1).value
K = c.WinDLL("kernel32", use_last_error=True)
A = c.WinDLL("advapi32", use_last_error=True)

def fn(lib, name, args, result):
    f = getattr(lib, name)
    f.argtypes, f.restype = args, result
    return f

class SA(c.Structure):
    _fields_ = [("size",w.DWORD),("sd",w.LPVOID),("inherit",w.BOOL)]

create = fn(K,"CreateNamedPipeW",[w.LPCWSTR,w.DWORD,w.DWORD,w.DWORD,w.DWORD,w.DWORD,w.DWORD,c.POINTER(SA)],w.HANDLE)
open_pipe = fn(K,"CreateFileW",[w.LPCWSTR,w.DWORD,w.DWORD,w.LPVOID,w.DWORD,w.DWORD,w.HANDLE],w.HANDLE)
connect = fn(K,"ConnectNamedPipe",[w.HANDLE,w.LPVOID],w.BOOL)
close = fn(K,"CloseHandle",[w.HANDLE],w.BOOL)
read = fn(K,"ReadFile",[w.HANDLE,w.LPVOID,w.DWORD,c.POINTER(w.DWORD),w.LPVOID],w.BOOL)
write = fn(K,"WriteFile",[w.HANDLE,w.LPVOID,w.DWORD,c.POINTER(w.DWORD),w.LPVOID],w.BOOL)
server_pid = fn(K,"GetNamedPipeServerProcessId",[w.HANDLE,c.POINTER(w.ULONG)],w.BOOL)
local_free = fn(K,"LocalFree",[w.LPVOID],w.LPVOID)
current_process = fn(K,"GetCurrentProcess",[],w.HANDLE)
current_thread = fn(K,"GetCurrentThread",[],w.HANDLE)
sddl_in = fn(A,"ConvertStringSecurityDescriptorToSecurityDescriptorW",[w.LPCWSTR,w.DWORD,c.POINTER(w.LPVOID),w.LPVOID],w.BOOL)
sddl_out = fn(A,"ConvertSecurityDescriptorToStringSecurityDescriptorW",[w.LPVOID,w.DWORD,w.DWORD,c.POINTER(w.LPWSTR),w.LPVOID],w.BOOL)
get_sd = fn(A,"GetSecurityInfo",[w.HANDLE,w.DWORD,w.DWORD,w.LPVOID,w.LPVOID,w.LPVOID,w.LPVOID,c.POINTER(w.LPVOID)],w.DWORD)
impersonate = fn(A,"ImpersonateNamedPipeClient",[w.HANDLE],w.BOOL)
revert = fn(A,"RevertToSelf",[],w.BOOL)
open_thread_token = fn(A,"OpenThreadToken",[w.HANDLE,w.DWORD,w.BOOL,c.POINTER(w.HANDLE)],w.BOOL)
open_process_token = fn(A,"OpenProcessToken",[w.HANDLE,w.DWORD,c.POINTER(w.HANDLE)],w.BOOL)
get_token = fn(A,"GetTokenInformation",[w.HANDLE,c.c_int,w.LPVOID,w.DWORD,c.POINTER(w.DWORD)],w.BOOL)
sid_string = fn(A,"ConvertSidToStringSidW",[w.LPVOID,c.POINTER(w.LPWSTR)],w.BOOL)

class Hold(Exception):
    pass

def need(ok, stage, winerror=None):
    if not ok:
        err = c.get_last_error() if winerror is None else winerror
        raise Hold(stage,err)

def emit(status, **fields):
    print(json.dumps(dict(status=status, **fields),sort_keys=True,separators=(",",":")),flush=True)

def actor(expected):
    existing = runpy.run_path(str(Path(__file__).with_name("local_observation_131.py")))
    existing["verify_effective_sid"](expected, ordinary=True)
    t=w.HANDLE()
    need(open_process_token(current_process(),QUERY,c.byref(t)),"ACTOR_TOKEN")
    try:
        level, n=w.DWORD(),w.DWORD()
        need(get_token(t,18,c.byref(level),c.sizeof(level),c.byref(n)) and level.value==1,
             "ACTOR_ORDINARY",0)
    finally:
        close(t)

def inspect_peer(handle, expected, custodian):
    need(impersonate(handle),"PEER_IMPERSONATE")
    try:
        token=w.HANDLE()
        need(open_thread_token(current_thread(),QUERY,True,c.byref(token)),"PEER_TOKEN")
        try:
            level,n=w.DWORD(),w.DWORD()
            need(get_token(token,9,c.byref(level),c.sizeof(level),c.byref(n)) and level.value==1,
                 "PEER_IDENTIFICATION_LEVEL",0)
            get_token(token,1,None,0,c.byref(n))
            need(0<n.value<=4096,"PEER_SID_BOUND",0)
            mem=c.create_string_buffer(n.value)
            need(get_token(token,1,mem,n,c.byref(n)),"PEER_TOKEN_SID")
            opaque=c.cast(mem,c.POINTER(w.LPVOID))[0]
            text=w.LPWSTR()
            need(sid_string(opaque,c.byref(text)),"PEER_SID_STRING")
            try:
                need(text.value==expected and text.value!=custodian,"PEER_SID_BINDING",0)
            finally:
                local_free(c.cast(text,w.LPVOID))
        finally:
            close(token)
    finally:
        if not revert():
            # No more role work, including ACK, while reverting failed.
            os._exit(19)
    gone=w.HANDLE()
    if open_thread_token(current_thread(),QUERY,True,c.byref(gone)):
        close(gone)
        need(False,"PEER_TOKEN_NOT_REVERTED",0)
    need(c.get_last_error()==1008,"PEER_TOKEN_NOT_REVERTED")
    actor(custodian)

def get_pid(handle):
    n=w.ULONG()
    need(server_pid(handle,c.byref(n)) and n.value>0,"NATIVE_SERVER_PID")
    return n.value

def put(handle, data):
    need(type(data) is bytes and 0<len(data)<=64,"WRITE_BOUND",0)
    body=struct.pack(">H",len(data))+data
    n=w.DWORD()
    need(write(handle,body,len(body),c.byref(n),None) and n.value==len(body),"WRITE_FRAME")

def take(handle, size):
    out=bytearray()
    while len(out)<size:
        count=size-len(out)
        buf=c.create_string_buffer(count)
        n=w.DWORD()
        need(read(handle,buf,count,c.byref(n),None),"READ_FRAME")
        need(0<n.value<=count,"READ_COMPLETE",0)
        out.extend(buf.raw[:n.value])
    return bytes(out)

def take_frame(handle, expected_size):
    size=struct.unpack(">H",take(handle,2))[0]
    need(size==expected_size,"FRAME_LENGTH",0)
    return take(handle,size)

def create_server(path,custodian,candidate):
    sd=w.LPVOID()
    expected=f"D:P(A;;FA;;;{custodian})(A;;0x100083;;;{candidate})"
    need(sddl_in(expected,1,c.byref(sd),None),"NATIVE_DACL_CREATE")
    try:
        sa=SA(c.sizeof(SA),sd,False)
        # DUPLEX | FIRST_PIPE_INSTANCE | READ_CONTROL; byte/block | REJECT_REMOTE_CLIENTS.
        h=create(path,0x80003|READ_CONTROL,8,1,512,512,0,c.byref(sa))
        need(h not in (None,INVALID),"LOCAL_FIRST_INSTANCE")
    finally:
        local_free(sd)
    try:
        returned=w.LPVOID()
        status=get_sd(h,6,4,None,None,None,None,c.byref(returned)) # SE_KERNEL_OBJECT/DACL.
        need(status==0,"NATIVE_DACL_QUERY",status)
        try:
            text=w.LPWSTR()
            need(sddl_out(returned,1,4,c.byref(text),None),"NATIVE_DACL_SDDL")
            try:
                actual=text.value.upper()
                # Verify exact only-two ACEs, protection, and no inherited/broad SID.
                need(actual in (
                    expected.upper(),expected.upper().replace(";;FA;;;",";;0X1F01FF;;;")
                ),"NATIVE_DACL_DIFFERS",0)
            finally:
                local_free(c.cast(text,w.LPVOID))
        finally:
            local_free(returned)
    except BaseException:
        close(h)
        raise
    return h

def server(path,mine,candidate):
    h=create_server(path,mine,candidate)
    try:
        emit("READY",pid=os.getpid(),exact_acl=True,local_only=True)
        if not connect(h,None):
            need(c.get_last_error()==535,"FIRST_CONNECT") # ERROR_PIPE_CONNECTED.
        need(take_frame(h,6)==b"DF136C","CONTROL_PREFACE",0)
        inspect_peer(h,candidate,mine)
        put(h,b"ACK")
        payload=take_frame(h,32)
        need(hashlib.sha256(payload).hexdigest()==PIN,"BUSINESS_DIGEST",0)
        trailing=c.create_string_buffer(1)
        n=w.DWORD()
        ok=read(h,trailing,1,c.byref(n),None)
        need(not ok and c.get_last_error()==109,"NO_EXTRA_FRAME") # ERROR_BROKEN_PIPE.
        emit("FIRST_BYTE_AND_FRAME_OBSERVED",peer_sid_verified=True,reverted=True,ack_sent=True,
             data_frames=1,complete=True,declarative_digest=PIN,observed_eof=True)
    finally:
        close(h)

def client(path,role,expected_server):
    # Use identification-only SECURITY_SQOS_PRESENT|SECURITY_IDENTIFICATION.
    h=open_pipe(path,DATA_RIGHTS,0,None,3,0x110000,None)
    if role=="wrong":
        if h not in (None,INVALID):
            close(h)
            need(False,"WRONG_PRINCIPAL_CONNECTED",0)
        need(c.get_last_error()==5,"WRONG_NOT_ACCESS_DENIED")
        emit("WRONG_ACCESS_DENIED",winerror=5)
        return
    need(h not in (None,INVALID),"CANDIDATE_CONNECT")
    try:
        need(get_pid(h)==expected_server,"LIVE_SERVER_BIND",0)
        emit("SERVER_BIND",native_pid=expected_server)
        need(sys.stdin.buffer.readline(32)==b"PROCEED\n","BROKER_LIFETIME_BOUND",0)
        need(get_pid(h)==expected_server,"LIVE_SERVER_RECHECK",0)
        put(h,b"DF136C")
        need(take_frame(h,3)==b"ACK" and get_pid(h)==expected_server,"ACK_OR_SERVER_BIND",0)
        payload=bytes(range(32))
        need(hashlib.sha256(payload).hexdigest()==PIN,"SENDER_PIN",0)
        put(h,payload)
    finally:
        close(h)
    emit("CANDIDATE_FRAME_SENT",accepted_ack=True,data_frames=1)

def main():
    try:
        need(os.name=="nt" and os.environ.get("GITHUB_ACTIONS")=="true" and
             os.environ.get("GITHUB_REPOSITORY")=="eleancorleone-png/DistillFlow" and
             os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted" and
             os.environ.get("GITHUB_REF")==REF and os.environ.get("GITHUB_RUN_ATTEMPT")=="1" and
             sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,"HOST",0)
        role,pipe,mine,other=sys.argv[1:]
        need(role in ("server","candidate","wrong") and re.fullmatch(r"df136-[0-9a-f]{32}",pipe)
             and re.fullmatch(r"S-1-5-21(?:-\d+){4}",mine),"ARGUMENT_SCOPE",0)
        actor(mine)
        path="\\\\.\\pipe\\"+pipe
        if role=="server":
            need(re.fullmatch(r"S-1-5-21(?:-\d+){4}",other) and mine!=other,"CUSTODY_SIDS",0)
            server(path,mine,other)
        else:
            need(other.isascii() and other.isdecimal() and 0<int(other)<=4294967295,"EXPECTED_PID",0)
            client(path,role,int(other))
    except Hold as exc:
        emit("HOLD",stage=exc.args[0],winerror=exc.args[1])
        return 2
    except (OSError,ValueError,TypeError,AttributeError,RuntimeError):
        emit("HOLD",stage="UNEXPECTED_NATIVE_OR_IO",winerror=0)
        return 2
    return 0

if __name__=="__main__":
    raise SystemExit(main())
