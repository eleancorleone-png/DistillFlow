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

REF = "refs/heads/work/w11-sealed-third-reader-137"
PIN = "630dcd2966c4336691125448bbb25b4ff412a49c732db2c8abc1b8581bd710dd"
QUERY = 0x8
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
        # DUPLEX already permits DACL readback; FIRST_PIPE_INSTANCE, byte/block, local only.
        h=create(path,0x80003,8,1,512,512,0,c.byref(sa))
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


class Info(c.Structure):
    _fields_ = [("attrs",w.DWORD),("creation",w.FILETIME),("access",w.FILETIME),
                ("modified",w.FILETIME),("volume",w.DWORD),("size_hi",w.DWORD),
                ("size_lo",w.DWORD),("links",w.DWORD),("id_hi",w.DWORD),("id_lo",w.DWORD)]

get_info=fn(K,"GetFileInformationByHandle",[w.HANDLE,c.POINTER(Info)],w.BOOL)
flush=fn(K,"FlushFileBuffers",[w.HANDLE],w.BOOL)

def stamp(t):
    return (t.dwHighDateTime,t.dwLowDateTime)

def identity(h, directory=False):
    i=Info()
    need(get_info(h,c.byref(i)),"FILE_INFO")
    need(not (i.attrs & 0x400) and bool(i.attrs & 0x10)==directory and
         (directory or i.links==1),"FILE_OBJECT",0)
    ids=(i.volume,i.id_hi,i.id_lo)
    need(bool(i.id_hi or i.id_lo),"FILE_ID",0)
    return ids, (i.size_hi<<32)|i.size_lo, stamp(i.creation), stamp(i.modified), i.attrs

def open_obj(path, access, disposition=3, directory=False):
    # Share only reads and never follow the final component.
    h=open_pipe(str(path),access,1,None,disposition,0x200000|(0x2000000 if directory else 0),None)
    need(h not in (None,INVALID),"OPEN_NATIVE")
    return h

def publish(path,data):
    h=open_obj(path,0x40000080,1)
    try:
        n=w.DWORD()
        need(write(h,data,len(data),c.byref(n),None) and n.value==len(data),"SEAL_WRITE")
        need(flush(h),"SEAL_FLUSH")
        after=identity(h)
        need(after[1]==len(data),"SEAL_LENGTH",0)
        return after[0]
    finally:
        need(close(h),"SEAL_CLOSE")

def bounded(h,cap):
    before=identity(h)
    need(0<before[1]<=cap,"READ_BOUNDS",0)
    body=take(h,before[1])
    one=c.create_string_buffer(1); n=w.DWORD()
    need(read(h,one,1,c.byref(n),None) and n.value==0,"READ_EOF")
    need(identity(h)==before,"READ_OBJECT_CHANGED",0)
    return body,before[0]

def seal_frame(path,occurrence,owner,payload):
    parent=open_obj(path,0x80,directory=True)
    try:
        identity(parent,True)
        rawid=publish(path/"original.bin",payload)
        receipt=dict(schema="DF137-1",occurrence=occurrence,custodian=owner,
                     count=len(payload),sha256=PIN,raw_id=rawid)
        return publish(path/"receipt.json",(json.dumps(receipt,sort_keys=True,separators=(",",":"))+"\n").encode("ascii"))
    finally:
        close(parent)

def readback(path,occurrence,owner,expected_receipt_id,wrong):
    parent=open_obj(path,0x80,directory=True)
    try:
        identity(parent,True)
        h=open_obj(path/"receipt.json",0x80000000)
        try:
            body,rid=bounded(h,512)
            need(rid==expected_receipt_id,"RECEIPT_ID_BINDING",0)
            j=json.loads(body)
            need(type(j) is dict and body==(json.dumps(j,sort_keys=True,separators=(",",":"))+"\n").encode("ascii")
                 and set(j)=={"schema","occurrence","custodian","count","sha256","raw_id"} and
                 j["schema"]=="DF137-1" and j["custodian"]==owner and j["count"]==32 and j["sha256"]==PIN and
                 type(j["occurrence"]) is str and re.fullmatch(r"[0-9a-f]{32}",j["occurrence"])
                 and type(j["raw_id"]) is list and len(j["raw_id"])==3 and all(type(k) is int and 0<=k<=0xffffffff for k in j["raw_id"]),
                 "RECEIPT_BINDING",0)
            if wrong:
                need(j["occurrence"]!=occurrence,"WRONG_OCCURRENCE_COLLISION",0)
                emit("WRONG_OCCURRENCE_REFUSED",payload_opened=False)
                return
            need(j["occurrence"]==occurrence,"OCCURRENCE_BINDING",0)
            raw=open_obj(path/"original.bin",0x80000000)
            try:
                payload,raw_id=bounded(raw,32)
                need(raw_id==tuple(j["raw_id"]) and len(payload)==32 and hashlib.sha256(payload).hexdigest()==PIN,
                     "RAW_BINDING",0)
            finally:
                close(raw)
        finally:
            close(h)
    finally:
        close(parent)
    emit("ORIGINAL_READBACK",sha256=PIN,count=32,exact_occurrence=True,identity_and_stability=True)

FILE_DENY=(("WRITE",2),("APPEND",4),("DELETE",0x10000),("WRITE_DAC",0x40000),("WRITE_OWNER",0x80000))
PARENT_DENY=(("ADD_FILE",2),("ADD_SUBDIR",4),("DELETE_CHILD",0x40),("WRITE_DAC",0x40000),("WRITE_OWNER",0x80000))
def deny_rights(path):
    for target,object_path,rights,directory in (
        ("DIR",path,PARENT_DENY,True),
        ("RAW",path/"original.bin",FILE_DENY,False),
        ("RECEIPT",path/"receipt.json",FILE_DENY,False)):
        baseline=open_obj(object_path,0,directory=directory)
        try:
            identity(baseline,directory)
        finally:
            close(baseline)
        for label,mask in rights:
            h=open_pipe(str(object_path),mask,7,None,3,0x200000|(0x2000000 if directory else 0),None)
            err=c.get_last_error()
            if h not in (None,INVALID):
                close(h)
                need(False,target+"_"+label+"_GRANTED",0)
            need(err==5,target+"_"+label+"_NOT_ACCESS_DENIED",err)
    emit("RIGHTS_ACCESS_DENIED",files_each=5,parent=5,winerror=5)

def server(path,mine,candidate,custody,occurrence):
    h=create_server(path,mine,candidate)
    try:
        emit("READY",pid=os.getpid(),exact_acl=True,local_only=True)
        if not connect(h,None):
            need(c.get_last_error()==535,"FIRST_CONNECT") # ERROR_PIPE_CONNECTED.
        need(take_frame(h,6)==b"DF137C","CONTROL_PREFACE",0)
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
        receipt_id=seal_frame(custody,occurrence,mine,payload)
        emit("SEALED",receipt_id=receipt_id,sealed=True)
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
        put(h,b"DF137C")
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
        role,pipe,mine,other,custody,occurrence,receipt_id=sys.argv[1:]
        need(role in ("server","candidate","wrong","reader","stale","deny") and re.fullmatch(r"df137-[0-9a-f]{32}",pipe)
             and re.fullmatch(r"S-1-5-21(?:-\d+){4}",mine),"ARGUMENT_SCOPE",0)
        actor(mine)
        path="\\\\.\\pipe\\"+pipe
        custody=Path(custody)
        need(custody.is_absolute() and re.fullmatch("[A-Za-z]:",custody.drive)
             and custody == Path(custody.anchor)/pipe/"sealed"
             and re.fullmatch(r"[0-9a-f]{32}",occurrence),"CUSTODY_PATH_SCOPE",0)
        if role=="deny":
            deny_rights(custody)
            return 0
        if role in ("reader","stale"):
            need(re.fullmatch(r"S-1-5-21(?:-\d+){4}",other) and mine!=other and
                 re.fullmatch(r"[0-9]{1,10}(?:,[0-9]{1,10}){2}",receipt_id),"READBACK_SCOPE",0)
            readback(custody,occurrence,other,tuple(map(int,receipt_id.split(","))),role=="stale")
            return 0
        if role=="server":
            need(re.fullmatch(r"S-1-5-21(?:-\d+){4}",other) and mine!=other,"CUSTODY_SIDS",0)
            server(path,mine,other,custody,occurrence)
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
