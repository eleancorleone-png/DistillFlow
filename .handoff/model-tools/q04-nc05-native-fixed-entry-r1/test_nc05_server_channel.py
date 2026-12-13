"""Linux-only synthetic C integration: real #24 receiver + passive server;
no real pipes, accounts, tokens, credentials, security descriptors or network.
"""
from pathlib import Path
import tempfile
import subprocess
import sys
from test_nc05_controller_rx import WIN

EXTRA = """
typedef int32_t LONG;
typedef uint32_t ULONG;
typedef struct { void *Sid; } SidEntry;
typedef struct { SidEntry User; } TOKEN_USER;
typedef struct { DWORD GroupCount; SidEntry Groups[1]; } TOKEN_GROUPS;
typedef struct { DWORD TokenIsElevated; } TOKEN_ELEVATION;
typedef int TOKEN_ELEVATION_TYPE;
typedef struct { LUID TokenId,AuthenticationId,ModifiedId; int TokenType; } TOKEN_STATISTICS;
typedef int TOKEN_INFORMATION_CLASS;
enum { TokenUser=1,TokenGroups,TokenElevation,TokenElevationType,TokenSessionId,TokenStatistics };
enum { TokenElevationTypeDefault=1, TokenPrimary=1, WinBuiltinAdministratorsSid=26,
       HANDLE_FLAG_INHERIT=1,TOKEN_QUERY=8,FILE_GENERIC_READ=0x120089,FILE_WRITE_DATA=2,
       FILE_WRITE_ATTRIBUTES=0x100,ACL_REVISION=2,SECURITY_DESCRIPTOR_REVISION=1,
       SE_DACL_PROTECTED=4096,PIPE_ACCESS_DUPLEX=3,FILE_FLAG_FIRST_PIPE_INSTANCE=0x80000,
       FILE_FLAG_OVERLAPPED=0x40000000, PIPE_WAIT=0, PIPE_REJECT_REMOTE_CLIENTS=8,
       WAIT_TIMEOUT=258, ERROR_NO_TOKEN=1008, ERROR_PIPE_CONNECTED=535 };
typedef struct { int count; } ACL;
typedef int ACCESS_ALLOWED_ACE;
typedef struct { void *owner; ACL *acl; BOOL protected; } SECURITY_DESCRIPTOR;
typedef struct { DWORD size; SECURITY_DESCRIPTOR *sd; BOOL inherit; } SECURITY_ATTRIBUTES;
BOOL GetHandleInformation(HANDLE,DWORD*);
BOOL IsValidSid(void*);
DWORD GetLengthSid(void*);
BOOL GetTokenInformation(HANDLE,TOKEN_INFORMATION_CLASS,void*,DWORD,DWORD*);
BOOL EqualSid(void*,void*);
BOOL IsWellKnownSid(void*,int);
BOOL OpenProcessToken(HANDLE,DWORD,HANDLE*);
BOOL CloseHandle(HANDLE);
HANDLE GetCurrentThread(void);
BOOL OpenThreadToken(HANDLE,DWORD,BOOL,HANDLE*);
BOOL GetNamedPipeClientProcessId(HANDLE,ULONG*);
BOOL GetNamedPipeClientSessionId(HANDLE,ULONG*);
DWORD GetProcessId(HANDLE);
BOOL GetProcessTimes(HANDLE,FILETIME*,FILETIME*,FILETIME*,FILETIME*);
HANDLE GetCurrentProcess(void);
DWORD WaitForSingleObject(HANDLE,DWORD);
BOOL InitializeAcl(ACL*,DWORD,DWORD);
BOOL AddAccessAllowedAce(ACL*,DWORD,DWORD,void*);
BOOL InitializeSecurityDescriptor(SECURITY_DESCRIPTOR*,DWORD);
BOOL SetSecurityDescriptorOwner(SECURITY_DESCRIPTOR*,void*,BOOL);
BOOL SetSecurityDescriptorDacl(SECURITY_DESCRIPTOR*,BOOL,ACL*,BOOL);
BOOL SetSecurityDescriptorControl(SECURITY_DESCRIPTOR*,DWORD,DWORD);
BOOL IsValidSecurityDescriptor(SECURITY_DESCRIPTOR*);
HANDLE CreateNamedPipeW(const wchar_t*,DWORD,DWORD,DWORD,DWORD,DWORD,DWORD,SECURITY_ATTRIBUTES*);
BOOL ConnectNamedPipe(HANDLE,OVERLAPPED*);
DWORD GetCurrentThreadId(void);
LONG InterlockedCompareExchange(volatile LONG*,LONG,LONG);
HANDLE CreateEventW(void*,BOOL,BOOL,const wchar_t*);
"""
FIX = r"""
#if !defined(__linux__) || defined(_WIN32) || !defined(SYNTHETIC_SERVER)
#error synthetic Linux only
#endif
#include "nc05_server_channel_r1.h"
#include <assert.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>
static int mode, pipe_id, self, peer, peer_t, self_t, thread, events[3];
static int starts,finishes,checks,created,accepted,reads,writes,cancelled,opened,closed,quarantine;
static DWORD error;
static ULONGLONG tick = 10;
static BYTE client[12]={1,1,0,0,0,0,0,5,1},owner[12]={1,1,0,0,0,0,0,5,2};
static OVERLAPPED *connect_op,*read_op,*write_op;
ULONGLONG GetTickCount64(void){return tick;}
DWORD GetLastError(void){return error;}
BOOL df_nc05_server_begin_r1(ULONGLONG limit, struct df_nc05_server_pin_r1 *pin){
    assert(++starts==1 && limit==2010);
    if(mode==1)return FALSE;
    pin->deadline=mode==2?10:110;
    pin->executor=&peer;
    pin->controller_sid_size=12;
    memcpy(pin->controller_sid,mode==3?client:owner,12);
    struct df_nc05_native_registration_r1 *r=&pin->original;
    r->abi=1;
    r->expected.sid_size=12;
    memcpy(r->expected.sid,client,12);
    r->expected.process_id=123;
    r->expected.session_id=1;
    r->expected.process_birth.low=2;
    r->expected.token_id.low=3;
    r->expected.authentication_id.low=4;
    r->expected.modified_id.low=5;
    memset(r->release,1,32);memset(r->attempt,2,32);memset(r->registration,3,32);
    memset(r->prearmed_observer,4,32);memset(r->protected_fixture,5,32);
    memset(r->schedule,6,32);memset(r->profile,7,32);memset(r->host_epoch,8,32);
    if(mode==4)memset(r->attempt,0,32);
    return TRUE;
}
BOOL df_nc05_server_still_current_r1(const struct df_nc05_server_pin_r1 *p,HANDLE h,ULONGLONG limit){
    assert(p->executor==&peer && limit==110);
    assert(h==(checks?&pipe_id:NULL)); ++checks;
    return mode!=5 && !(mode==6 && checks==5);
}
void df_nc05_server_end_r1(BOOL q){ ++finishes;quarantine=q; }
BOOL GetHandleInformation(HANDLE h,DWORD*f){ *f=mode==7 && h==&peer;return TRUE; }
BOOL IsValidSid(void*s){return s!=NULL;}
DWORD GetLengthSid(void*s){assert(s);return 12;}
BOOL EqualSid(void*a,void*b){return !memcmp(a,b,12);}
BOOL IsWellKnownSid(void*s,int n){assert(s && n==26);return mode==8;}
BOOL GetTokenInformation(HANDLE h,int k,void*d,DWORD n,DWORD*got){
    memset(d,0,n); *got=n;
    switch(k){
    case TokenUser: ((TOKEN_USER*)d)->User.Sid=h==&self_t?owner:client;break;
    case TokenGroups:((TOKEN_GROUPS*)d)->GroupCount=1;((TOKEN_GROUPS*)d)->Groups[0].Sid=client;break;
    case TokenElevation: ((TOKEN_ELEVATION*)d)->TokenIsElevated=mode==9;break;
    case TokenElevationType:*(int*)d=mode==10?2:1;break;
    case TokenSessionId:*(DWORD*)d=1;break;
    case TokenStatistics:{
        TOKEN_STATISTICS *s=d;
        s->TokenType=1;s->TokenId.low=3;s->AuthenticationId.low=4;
        s->ModifiedId.low=mode==11?6:5; break;
    }
    default:assert(0);
    }
    return TRUE;
}
BOOL OpenProcessToken(HANDLE h,DWORD rights,HANDLE*t){
    assert(rights==TOKEN_QUERY); *t=h==&self?&self_t:&peer_t; return TRUE;
}
BOOL CloseHandle(HANDLE h){
    assert(h!=&peer && h!=&self);
    if(h!=&self_t && h!=&peer_t) ++closed;
    return TRUE;
}
HANDLE GetCurrentThread(void){return &thread;}
BOOL OpenThreadToken(HANDLE h,DWORD n,BOOL a,HANDLE*t){
    assert(h==&thread && n==TOKEN_QUERY && a);*t=&self_t;error=ERROR_NO_TOKEN;return mode==12;
}
BOOL GetNamedPipeClientProcessId(HANDLE h,ULONG*i){assert(h==&pipe_id);*i=mode==13?124:123;return TRUE;}
BOOL GetNamedPipeClientSessionId(HANDLE h,ULONG*i){assert(h==&pipe_id);*i=mode==14?2:1;return TRUE;}
DWORD GetProcessId(HANDLE h){assert(h==&peer);return 123;}
BOOL GetProcessTimes(HANDLE h,FILETIME*b,FILETIME*e,FILETIME*k,FILETIME*u){
    assert(h==&peer && e && k && u);b->low=mode==15?3:2;b->high=0;return TRUE;
}
HANDLE GetCurrentProcess(void){return &self;}
DWORD WaitForSingleObject(HANDLE h,DWORD t){assert(h==&peer && !t);return mode==16?0:WAIT_TIMEOUT;}
BOOL InitializeAcl(ACL*a,DWORD n,DWORD v){assert(v==2 && n>=sizeof(ACL));a->count=0;return TRUE;}
BOOL AddAccessAllowedAce(ACL*a,DWORD v,DWORD mask,void*s){
    assert(v==2 && mask==0x12008b && !(mask & (4 | FILE_WRITE_ATTRIBUTES)) && EqualSid(s,client));++a->count;return mode!=17;
}
BOOL InitializeSecurityDescriptor(SECURITY_DESCRIPTOR*d,DWORD v){assert(d && v==1);return TRUE;}
BOOL SetSecurityDescriptorOwner(SECURITY_DESCRIPTOR*d,void*s,BOOL def){assert(!def);d->owner=s;return TRUE;}
BOOL SetSecurityDescriptorDacl(SECURITY_DESCRIPTOR*d,BOOL yes,ACL*a,BOOL def){
    assert(yes && !def);d->acl=a;return TRUE;
}
BOOL SetSecurityDescriptorControl(SECURITY_DESCRIPTOR*d,DWORD m,DWORD set){
    assert(m==4096 && set==4096);d->protected=TRUE;return TRUE;
}
BOOL IsValidSecurityDescriptor(SECURITY_DESCRIPTOR*d){assert(d);return mode!=18;}
HANDLE CreateNamedPipeW(const wchar_t*name,DWORD modebits,DWORD cfg,DWORD instances,
                        DWORD out,DWORD in,DWORD timeout,SECURITY_ATTRIBUTES*sa){
    assert(!wcscmp(name,L"\\\\.\\pipe\\DistillFlow.W07.Q04.NC05.R1"));
    assert(modebits==0x40080003 && cfg==14 && instances==1 && out==8 && in==168 && !timeout);
    assert(!sa->inherit && sa->sd->acl->count==1 && sa->sd->protected && EqualSid(sa->sd->owner,owner));
    ++created;return mode==19?INVALID_HANDLE_VALUE:&pipe_id;
}
BOOL ConnectNamedPipe(HANDLE h,OVERLAPPED*op){
    assert(h==&pipe_id && op->hEvent==&events[0]);++accepted;connect_op=op;
    error=mode==20?ERROR_PIPE_CONNECTED:mode==21?109:ERROR_IO_PENDING;
    return mode==22;
}
DWORD GetCurrentThreadId(void){return 1;}
LONG InterlockedCompareExchange(volatile LONG *x,LONG y,LONG z){
    LONG r=*x;if(r==z)*x=y;return r;
}
HANDLE CreateEventW(void*attrs,BOOL manual,BOOL initial,const wchar_t*name){
    assert(!attrs && manual && !initial && !name && opened<3);return &events[opened++];
}
BOOL GetNamedPipeInfo(HANDLE h,DWORD*f,DWORD*a,DWORD*b,DWORD*c){
    assert(h==&pipe_id && !a && !b && !c);*f=5;return TRUE;
}
BOOL GetNamedPipeHandleStateW(HANDLE h,DWORD*f,DWORD*a,DWORD*b,DWORD*c,void*d,DWORD e){
    assert(h==&pipe_id && !a && !b && !c && !d && !e);*f=2;return TRUE;
}
BOOL ReadFile(HANDLE h,void*d,DWORD n,DWORD*g,OVERLAPPED*op){
    assert(h==&pipe_id && op->hEvent==&events[1] && n==168 && !g && checks==4);
    read_op=op; ++reads;memcpy(d,"NC05REQ1",8);
    for(int i=0;i<5;++i)memset((BYTE*)d+8+32*i,i+1,32);
    if(mode==23)++((BYTE*)d)[80];
    return TRUE;
}
BOOL WriteFile(HANDLE h,const void*d,DWORD n,DWORD*g,OVERLAPPED*op){
    assert(h==&pipe_id && op->hEvent==&events[2] && n==8 && !g && checks==5);
    write_op=op;++writes;assert(!memcmp(d,mode==23?"NC05HLD1":"NC05ACK1",8));return TRUE;
}
BOOL GetOverlappedResultEx(HANDLE h,OVERLAPPED*op,DWORD*got,DWORD budget,BOOL alert){
    assert(h==&pipe_id && budget==100 && !alert);
    if(op==connect_op){if(mode==24)tick=110;return mode!=25;}
    if(op==read_op){*got=168;return mode!=26;}
    assert(op==write_op);*got=8;return mode!=27;
}
BOOL CancelIoEx(HANDLE h,OVERLAPPED*op){
    assert(h==&pipe_id && op==(mode==25?connect_op:mode==26?read_op:write_op));
    ++cancelled;return FALSE;
}
int main(int argc,char**argv){
    assert(argc==2);mode=atoi(argv[1]);
    df_nc05_server_handshake_once_r1();
    df_nc05_server_handshake_once_r1();
    int ok=mode==0 || mode==20 || mode==22 || mode==23 || mode==27;
    assert(starts==1 && finishes==(mode!=1));
    assert(writes==ok && reads==(ok || mode==6 || mode==26));
    assert(quarantine==(mode>=25) && cancelled==quarantine);
    assert(accepted==(created && mode!=19) && created<=1);
    assert(closed==(quarantine?0:opened+accepted));
    return 0;
}
"""
if __name__ == "__main__":
    if sys.platform != "linux":
        raise SystemExit("Linux synthetic only")
    here = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        (tmp / "windows.h").write_text(WIN + EXTRA)
        (tmp / "fixture.c").write_text(FIX)
        subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-pedantic", "-Werror",
                        "-O2", "-DSYNTHETIC_SERVER", "-I", d, "-I", str(here),
                        str(here / "nc05_controller_rx_r1.c"), str(here / "nc05_server_channel_r1.c"),
                        str(tmp / "fixture.c"), "-o", str(tmp / "test")], check=True, timeout=30)
        for i in range(28):
            subprocess.run([str(tmp / "test"), str(i)], check=True, timeout=3)
        print("Linux synthetic server + receiver: 28 passed")
