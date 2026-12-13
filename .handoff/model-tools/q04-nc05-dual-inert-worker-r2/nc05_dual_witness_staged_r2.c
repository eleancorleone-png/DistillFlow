/* Frozen two-principal transport witness. Source candidate only:
 * one new test-only local endpoint, no ledger/issuer/Candidate/application
 * work, no credentials, no account or existing ACL changes. */
#include "nc05_dual_witness_policy_r1.h"
#include "nc05_dual_inert_stage_r2.h"
#include "nc05_ipc_client_byte_r2.h"
#include <stdint.h>
#include <stdio.h>

#if defined(DF_DUAL_SERVER_BUILD) == defined(DF_DUAL_CLIENT_BUILD)
#error Build exactly one role; no runtime role/target selection.
#endif
#ifdef DF_DUAL_SERVER_BUILD
#define ROLE DF_DUAL_SERVER
#else
#define ROLE DF_DUAL_CLIENT
#endif

static struct df_nc05_dual_witness_plan_r1 plan;
static const wchar_t endpoint[] = L"\\\\.\\pipe\\DistillFlow.W07.Q04.NC05.DualWitness.R1";
static HANDLE channel_owned;
static BOOL quarantined;
typedef struct df_nc05_native_identity_r1 Identity;

static BOOL valid(HANDLE h) { return h != NULL && h != INVALID_HANDLE_VALUE; }
static BOOL private_handle(HANDLE h) {
    DWORD flags = 0;
    return valid(h) && GetHandleInformation(h,&flags) && !(flags & HANDLE_FLAG_INHERIT);
}
static DWORD left(ULONGLONG limit) {
    ULONGLONG now = GetTickCount64();
    return now < limit && limit-now <= 2000u ? (DWORD)(limit-now) : 0;
}
static BOOL proc_match(HANDLE h,const Identity *i) {
    FILETIME birth,a,b,c;
    return GetProcessId(h)==i->process_id && GetProcessTimes(h,&birth,&a,&b,&c) &&
        birth.dwLowDateTime == i->process_birth.dwLowDateTime &&
        birth.dwHighDateTime == i->process_birth.dwHighDateTime;
}
static BOOL luid(LUID a,LUID b) { return a.LowPart==b.LowPart && a.HighPart==b.HighPart; }
static BOOL stats_match(const TOKEN_STATISTICS *a,const Identity *i) {
    return a->TokenType==TokenPrimary && luid(a->TokenId,i->token_id) &&
        luid(a->AuthenticationId,i->authentication_id) && luid(a->ModifiedId,i->modified_id);
}
static BOOL fixed_info(HANDLE t,TOKEN_INFORMATION_CLASS cls,void *out,DWORD size) {
    DWORD got=0;
    return GetTokenInformation(t,cls,out,size,&got) && got==size;
}
typedef union { TOKEN_USER user; TOKEN_GROUPS groups; BYTE bytes[16384]; } TokenBuf;
static BOOL sid_bounded(const TokenBuf *u,DWORD size,PSID sid) {
    uintptr_t start=(uintptr_t)u->bytes, pt=(uintptr_t)sid;
    size_t off, needed;
    if (!sid || pt<start || pt%sizeof(DWORD)!=0 || size>sizeof(u->bytes)) return FALSE;
    off=(size_t)(pt-start);
    if (off>(size_t)size || (size_t)size-off<8u) return FALSE;
    needed=8u+4u*u->bytes[off+1u];
    return needed<=(size_t)size-off && IsValidSid(sid);
}
static BOOL token_match(HANDLE t,const Identity *i) {
    TokenBuf u;
    TOKEN_STATISTICS first,last;
    TOKEN_ELEVATION elevated;
    TOKEN_ELEVATION_TYPE type;
    DWORD session, got, app_container, j;
    PSID sid;
    if (!fixed_info(t,TokenStatistics,&first,(DWORD)sizeof(first)) || !stats_match(&first,i) ||
        !fixed_info(t,TokenSessionId,&session,(DWORD)sizeof(session)) || session!=i->session_id ||
        !fixed_info(t,TokenElevation,&elevated,(DWORD)sizeof(elevated)) ||
        elevated.TokenIsElevated ||
        !fixed_info(t,TokenElevationType,&type,(DWORD)sizeof(type)) ||
        type!=TokenElevationTypeDefault ||
        !fixed_info(t,TokenIsAppContainer,&app_container,(DWORD)sizeof(app_container)) ||
        app_container ||
        !GetTokenInformation(t,TokenUser,&u,(DWORD)sizeof(u),&got) ||
        got<(DWORD)sizeof(TOKEN_USER)) return FALSE;
    sid=u.user.User.Sid;
    if (!sid_bounded(&u,got,sid) || GetLengthSid(sid)!=i->sid_size ||
        memcmp(sid,i->sid,i->sid_size)!=0 ||
        !GetTokenInformation(t,TokenGroups,&u,(DWORD)sizeof(u),&got) ||
        got<offsetof(TOKEN_GROUPS,Groups) || got>sizeof(u.bytes) ||
        (size_t)u.groups.GroupCount > (got - offsetof(TOKEN_GROUPS,Groups))/sizeof(SID_AND_ATTRIBUTES))
        return FALSE;
    for(j=0;j<u.groups.GroupCount;j++) {
        sid=u.groups.Groups[j].Sid;
        if (!sid_bounded(&u,got,sid) || IsWellKnownSid(sid,WinBuiltinAdministratorsSid)) return FALSE;
    }
    return fixed_info(t,TokenStatistics,&last,(DWORD)sizeof(last)) && stats_match(&last,i);
}
static const Identity *me(void) {
    return ROLE==DF_DUAL_SERVER ? &plan.controller : &plan.executor;
}
static const Identity *peer(void) {
    return ROLE==DF_DUAL_SERVER ? &plan.executor : &plan.controller;
}
static BOOL both_roles(void) {
    HANDLE self=GetCurrentProcess(), token=NULL;
    BOOL ok;
    if (!left(plan.deadline)) return FALSE;
    if (OpenThreadToken(GetCurrentThread(),TOKEN_QUERY,TRUE,&token)) {
        (void)CloseHandle(token);
        return FALSE;
    }
    if (GetLastError()!=ERROR_NO_TOKEN ||
        !private_handle(plan.held_peer_process) || !private_handle(plan.held_peer_primary_query) ||
        WaitForSingleObject(plan.held_peer_process,0)!=WAIT_TIMEOUT ||
        !proc_match(plan.held_peer_process,peer()) ||
        !token_match(plan.held_peer_primary_query,peer()) ||
        !proc_match(self,me()) || !OpenProcessToken(self,TOKEN_QUERY,&token)) return FALSE;
    ok=token_match(token,me());
    return CloseHandle(token) && ok && WaitForSingleObject(plan.held_peer_process,0)==WAIT_TIMEOUT &&
        left(plan.deadline);
}
static BOOL peer_channel(HANDLE p) {
    ULONG pid=0, sid=0;
#ifdef DF_DUAL_SERVER_BUILD
    if (!GetNamedPipeClientProcessId(p,&pid) || !GetNamedPipeClientSessionId(p,&sid)) return FALSE;
#else
    if (!GetNamedPipeServerProcessId(p,&pid) || !GetNamedPipeServerSessionId(p,&sid)) return FALSE;
#endif
    return pid==peer()->process_id && sid==peer()->session_id && both_roles() &&
        df_nc05_protected_dual_witness_confirm_r1(ROLE,&plan,p,FALSE) && left(plan.deadline);
}
#ifdef DF_DUAL_SERVER_BUILD
/* Reuse merged server's dedicated-object ACL shape and #31's 168/8 flow.
 * No impersonation or creation rights in the sole client ACE. */
static HANDLE open_server(void) {
    union { ACL acl; BYTE bytes[sizeof(ACL)+sizeof(ACCESS_ALLOWED_ACE)+SECURITY_MAX_SID_SIZE]; } d;
    SECURITY_DESCRIPTOR sd;
    SECURITY_ATTRIBUTES sa={(DWORD)sizeof(sa),&sd,FALSE};
    if (!InitializeAcl(&d.acl,(DWORD)sizeof(d),ACL_REVISION) ||
        !AddAccessAllowedAce(&d.acl,ACL_REVISION,FILE_GENERIC_READ|FILE_WRITE_DATA,plan.executor.sid) ||
        !InitializeSecurityDescriptor(&sd,SECURITY_DESCRIPTOR_REVISION) ||
        !SetSecurityDescriptorOwner(&sd,plan.controller.sid,FALSE) ||
        !SetSecurityDescriptorDacl(&sd,TRUE,&d.acl,FALSE) ||
        !SetSecurityDescriptorControl(&sd,SE_DACL_PROTECTED,SE_DACL_PROTECTED) ||
        !IsValidSecurityDescriptor(&sd) || !left(plan.deadline)) return NULL;
    return CreateNamedPipeW(endpoint,PIPE_ACCESS_DUPLEX|FILE_FLAG_FIRST_PIPE_INSTANCE|FILE_FLAG_OVERLAPPED,
        PIPE_TYPE_MESSAGE|PIPE_READMODE_MESSAGE|PIPE_WAIT|PIPE_REJECT_REMOTE_CLIENTS,1,8,168,0,&sa);
}
static OVERLAPPED connect_io, request_io, reply_io;
static BYTE request_buffer[DF_NC05_IPC_REQUEST_SIZE_R1+1];
static const BYTE ack[DF_NC05_IPC_RESPONSE_SIZE_R1]={'N','C','0','5','A','C','K','1'};
static BOOL complete(BOOL invoked,DWORD err,OVERLAPPED *io,DWORD *size) {
    if (!invoked && err!=ERROR_IO_PENDING) return FALSE;
    if (!left(plan.deadline) || !GetOverlappedResultEx(channel_owned,io,size,
        invoked ? 0 : left(plan.deadline),FALSE)) {
        if (!invoked) {
            quarantined=TRUE;
            (void)CancelIoEx(channel_owned,io);
        }
        return FALSE;
    }
    return left(plan.deadline)!=0;
}
static BOOL server(void) {
    BYTE expected[DF_NC05_IPC_REQUEST_SIZE_R1];
    DWORD err,count;
    BOOL invoked;
    connect_io.hEvent=CreateEventW(NULL,TRUE,FALSE,NULL);
    request_io.hEvent=CreateEventW(NULL,TRUE,FALSE,NULL);
    reply_io.hEvent=CreateEventW(NULL,TRUE,FALSE,NULL);
    if (!private_handle(connect_io.hEvent) || !private_handle(request_io.hEvent) ||
        !private_handle(reply_io.hEvent)) return FALSE;
    channel_owned=open_server();
    if (!private_handle(channel_owned) ||
        !df_nc05_protected_dual_witness_confirm_r1(ROLE,&plan,channel_owned,TRUE) ||
        !left(plan.deadline)) return FALSE;
    invoked=ConnectNamedPipe(channel_owned,&connect_io);
    err=invoked ? 0 : GetLastError();
    if (err!=ERROR_PIPE_CONNECTED && !complete(invoked,err,&connect_io,&count)) return FALSE;
    if (!peer_channel(channel_owned)) return FALSE;
    invoked=ReadFile(channel_owned,request_buffer,(DWORD)sizeof(request_buffer),NULL,&request_io);
    err=invoked ? 0 : GetLastError();
    df_dual_request_r1(expected);
    if (!complete(invoked,err,&request_io,&count) || count!=sizeof(expected) ||
        memcmp(request_buffer,expected,sizeof(expected)) || !peer_channel(channel_owned)) return FALSE;
    invoked=WriteFile(channel_owned,ack,(DWORD)sizeof(ack),NULL,&reply_io);
    err=invoked ? 0 : GetLastError();
    return complete(invoked,err,&reply_io,&count) && count==sizeof(ack);
}
#else
/* Reuse linked actual byte-mode R2 client with a test-only fixed lender.
 * This symbol must never be linked into a production executable. */
static const struct df_nc05_native_registration_r1 *requester;
static volatile LONG loaned;
BOOL df_nc05_ipc_borrow_verified_controller_channel_r1(
    const struct df_nc05_native_registration_r1 *r,const Identity *identity,
    ULONGLONG until,struct df_nc05_ipc_channel_loan_r1 *out) {
    if (!out) return FALSE;
    memset(out,0,sizeof(*out));
    if (InterlockedCompareExchange(&loaned,1,0) || !requester || r!=requester ||
        identity!=me() || until<plan.deadline || !left(plan.deadline) || !both_roles() ||
        !df_nc05_protected_dual_witness_confirm_r1(ROLE,&plan,NULL,TRUE)) return FALSE;
    channel_owned=CreateFileW(endpoint,GENERIC_READ|FILE_WRITE_DATA,0,NULL,OPEN_EXISTING,
        FILE_FLAG_OVERLAPPED|SECURITY_SQOS_PRESENT|SECURITY_IDENTIFICATION,NULL);
    if (!private_handle(channel_owned) || !peer_channel(channel_owned)) {
        if (valid(channel_owned) && !CloseHandle(channel_owned)) quarantined=TRUE;
        channel_owned=NULL;
        return FALSE;
    }
    out->pipe=channel_owned;
    out->expected_server_pid=peer()->process_id;
    out->deadline_tick_ms=plan.deadline;
    return TRUE;
}
static BOOL client(void) {
    struct df_nc05_native_registration_r1 r={0};
    r.abi=DF_NC05_NATIVE_ABI_R1;
    r.expected=plan.executor;
    memset(r.release,0xa5,sizeof(r.release));
    memset(r.attempt,0xa5,sizeof(r.attempt));
    memset(r.registration,0xa5,sizeof(r.registration));
    memset(r.prearmed_observer,0xa5,sizeof(r.prearmed_observer));
    memset(r.protected_fixture,0xa5,sizeof(r.protected_fixture));
    requester=&r;
    df_nc05_native_attempt_frozen_fixture_once_r1(&r,me());
    requester=NULL;
    /* #25 may own pending overlapped buffers/events; never close/reuse a
     * lent client pipe inside this witness. Dedicated process exit owns it. */
    if (valid(channel_owned)) quarantined=TRUE;
    return df_nc05_ipc_client_observation_r1()==DF_NC05_IPC_LOCAL_ACK_CLUE_ONLY_R1;
}
#endif

int wmain(int argc,wchar_t **unused) {
    ULONGLONG begin,hard_end;
    BOOL ok=FALSE, scoped=FALSE;
    (void)unused;
    if (argc!=1 || !df_dual_inert_stage_wait_r2(ROLE)) {
        puts("{\"phase\":\"INERT_HOLD\",\"transport_started\":false}");
        return 74;
    }
    begin=GetTickCount64();hard_end=begin+2000u;
    if (hard_end>begin &&
        df_nc05_protected_dual_witness_begin_r1(ROLE,hard_end,&plan) &&
        df_dual_plan_scope_r1(&plan,GetTickCount64(),hard_end) &&
        df_dual_inert_stage_matches_plan_r2(ROLE,&plan) && both_roles()) {
        scoped=TRUE;
#ifdef DF_DUAL_SERVER_BUILD
        ok=server();
        if (!quarantined) {
            if (valid(channel_owned) && !CloseHandle(channel_owned)) quarantined=TRUE;
            if (valid(reply_io.hEvent) && !CloseHandle(reply_io.hEvent)) quarantined=TRUE;
            if (valid(request_io.hEvent) && !CloseHandle(request_io.hEvent)) quarantined=TRUE;
            if (valid(connect_io.hEvent) && !CloseHandle(connect_io.hEvent)) quarantined=TRUE;
        }
#else
        ok=client();
#endif
    }
    /* Output no SIDs, handles, endpoint paths or enrollment bytes. Local
     * status is not epoch proof, observer evidence, or combined receipt. */
    printf("{\"role\":%u,\"preflight_checks_passed\":%s,\"local_transport_marker\":%s,"
           "\"retain_to_os_exit\":%s,\"independent_terminal_verified\":false}\n",(unsigned)ROLE,
        scoped?"true":"false",ok?"true":"false",quarantined?"true":"false");
    return ok ? 0 : 74;
}
