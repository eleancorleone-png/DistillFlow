/* Owner-supervised bootstrap for the fixed two-role synthetic diagnostic.
 * Separate worker and supervisor build. No process creation, credential
 * entry, privilege adjustment, PID-open, or access beyond directly owned
 * child handles here. Real role binary and launcher custody are prerequisite.
 */
#include "nc05_dual_inert_stage_r2.h"
#include "nc05_dual_witness_policy_r1.h"
#include <aclapi.h>
#include <sddl.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#ifndef DF_DUAL_OWNER_SID_W
#error Private pre-enrolled exact Owner SID required.
#endif
#ifndef _WIN64
#error Native x64 isolated fixture only.
#endif

enum { SEED=0, OFFER=1, PUBLISHED=2, OFFERED=3, COUNT=4 };
static const wchar_t *const object_names[2][COUNT]={
 {L"Local\\DistillFlow.NC05.Inert.S.Seed.R2",L"Local\\DistillFlow.NC05.Inert.S.Offer.R2",
  L"Local\\DistillFlow.NC05.Inert.S.Published.R2",L"Local\\DistillFlow.NC05.Inert.S.Offered.R2"},
 {L"Local\\DistillFlow.NC05.Inert.C.Seed.R2",L"Local\\DistillFlow.NC05.Inert.C.Offer.R2",
  L"Local\\DistillFlow.NC05.Inert.C.Published.R2",L"Local\\DistillFlow.NC05.Inert.C.Offered.R2"}
};
static const wchar_t go_name[]=L"Local\\DistillFlow.NC05.Inert.Go.R2";
static const BYTE magic[8]={'N','C','0','5','I','N','R','2'};
static const DWORD role_access[COUNT]={FILE_MAP_READ|READ_CONTROL,
 FILE_MAP_WRITE|READ_CONTROL,SYNCHRONIZE|READ_CONTROL,EVENT_MODIFY_STATE|READ_CONTROL};
typedef struct df_nc05_native_identity_r1 Identity;

static BOOL valid(HANDLE h) { return h && h!=INVALID_HANDLE_VALUE; }
static BOOL left(ULONGLONG end) {
    ULONGLONG now=GetTickCount64();
    return now<end && end-now<=DF_INERT_BOOT_MAX_MS_R2;
}
static DWORD wait_ms(ULONGLONG end) {
    ULONGLONG now=GetTickCount64();
    return now<end && end-now<=DF_INERT_BOOT_MAX_MS_R2 ? (DWORD)(end-now) : 0;
}
static BOOL safe_sid(const BYTE *sid,DWORD n) {
    return sid && n>=8 && n<=SECURITY_MAX_SID_SIZE && n==8u+4u*sid[1] && IsValidSid((PSID)sid);
}
static BOOL birth(HANDLE p,FILETIME *birth_time) {
    FILETIME a,b,c;
    return GetProcessTimes(p,birth_time,&a,&b,&c);
}
static BOOL same_birth(FILETIME a,FILETIME b) {
    return (a.dwLowDateTime||a.dwHighDateTime) &&
           a.dwLowDateTime==b.dwLowDateTime && a.dwHighDateTime==b.dwHighDateTime;
}
static BOOL fixed_token(HANDLE t,TOKEN_INFORMATION_CLASS cls,void *out,DWORD n) {
    DWORD got=0;
    return GetTokenInformation(t,cls,out,n,&got)&&got==n;
}
static BOOL snap(HANDLE proc,HANDLE tok,Identity *v) {
    union { TOKEN_USER u; TOKEN_GROUPS groups; BYTE bytes[16384]; } buf;
    TOKEN_STATISTICS s,last;
    TOKEN_ELEVATION raised;
    TOKEN_ELEVATION_TYPE type;
    DWORD got=0,sid_size=0,container=0,j;
    uintptr_t p,b;
    PSID sid;
    memset(v,0,sizeof(*v));
    v->process_id=GetProcessId(proc);
    if (!v->process_id || !birth(proc,&v->process_birth) ||
        !fixed_token(tok,TokenSessionId,&v->session_id,(DWORD)sizeof(v->session_id)) ||
        !v->session_id ||
        !fixed_token(tok,TokenStatistics,&s,(DWORD)sizeof(s)) || s.TokenType!=TokenPrimary ||
        !fixed_token(tok,TokenElevation,&raised,(DWORD)sizeof(raised)) || raised.TokenIsElevated ||
        !fixed_token(tok,TokenElevationType,&type,(DWORD)sizeof(type)) || type!=TokenElevationTypeDefault ||
        !fixed_token(tok,TokenIsAppContainer,&container,(DWORD)sizeof(container)) || container ||
        !GetTokenInformation(tok,TokenUser,&buf,(DWORD)sizeof(buf),&got) ||
        got<(DWORD)sizeof(TOKEN_USER) || got>(DWORD)sizeof(buf)) return FALSE;
    sid=buf.u.User.Sid;p=(uintptr_t)sid;b=(uintptr_t)buf.bytes;
    if (!sid || p<b || p-b>got || got-(p-b)<8u) return FALSE;
    sid_size=8u+4u*((const BYTE *)sid)[1];
    if (sid_size>got-(p-b) || !safe_sid((const BYTE *)sid,sid_size)) return FALSE;
    v->sid_size=sid_size;memcpy(v->sid,sid,sid_size);
    v->token_id=s.TokenId; v->authentication_id=s.AuthenticationId;v->modified_id=s.ModifiedId;
    if (!GetTokenInformation(tok,TokenGroups,&buf,(DWORD)sizeof(buf),&got) ||
        got<offsetof(TOKEN_GROUPS,Groups)||got>sizeof(buf) ||
        buf.groups.GroupCount>(got - offsetof(TOKEN_GROUPS,Groups))/sizeof(SID_AND_ATTRIBUTES)) return FALSE;
    for(j=0;j<buf.groups.GroupCount;j++) {
        sid=buf.groups.Groups[j].Sid; p=(uintptr_t)sid;b=(uintptr_t)buf.bytes;
        if (!sid || p<b || p-b>got || got-(p-b)<8u) return FALSE;
        sid_size=8u+4u*((const BYTE *)sid)[1];
        if (sid_size>got-(p-b) || !safe_sid((const BYTE *)sid,sid_size) ||
            IsWellKnownSid(sid,WinBuiltinAdministratorsSid)) return FALSE;
    }
    return fixed_token(tok,TokenStatistics,&last,(DWORD)sizeof(last)) &&
           last.TokenType==TokenPrimary &&
           last.TokenId.HighPart==s.TokenId.HighPart && last.TokenId.LowPart==s.TokenId.LowPart &&
           last.AuthenticationId.HighPart==s.AuthenticationId.HighPart &&
           last.AuthenticationId.LowPart==s.AuthenticationId.LowPart &&
           last.ModifiedId.HighPart==s.ModifiedId.HighPart && last.ModifiedId.LowPart==s.ModifiedId.LowPart;
}
static BOOL fixed_owner(PSID *out) {
    if (!ConvertStringSidToSidW(DF_DUAL_OWNER_SID_W,out)) return FALSE;
    if (IsValidSid(*out) && *GetSidSubAuthorityCount(*out)==5u &&
        *GetSidSubAuthority(*out,0)==21u) return TRUE;
    (void)LocalFree(*out); *out=NULL;
    return FALSE;
}

struct allowed { PSID who; DWORD mask; };
static struct allowed allowed_pair(PSID who,DWORD mask) {
    struct allowed ret={who,mask}; return ret;
}
static struct allowed allow(PSID who,DWORD mask) {
    struct allowed a={who,mask};
    return a;
}
static BOOL verify_object(HANDLE obj,PSID owner,const struct allowed *expected,unsigned n) {
    PSID seen_owner=NULL;
    PACL acl=NULL;
    PSECURITY_DESCRIPTOR sd=NULL;
    SECURITY_DESCRIPTOR_CONTROL flags=0;
    DWORD revision=0;
    unsigned i,j, grant=0;
    BOOL ok=FALSE;
    if (GetSecurityInfo(obj,SE_KERNEL_OBJECT,OWNER_SECURITY_INFORMATION|DACL_SECURITY_INFORMATION,
        &seen_owner,NULL,&acl,NULL,&sd)!=ERROR_SUCCESS) goto done;
    if (!seen_owner || !IsValidSid(seen_owner) || !EqualSid(owner,seen_owner) ||
        !GetSecurityDescriptorControl(sd,&flags,&revision) || !(flags&SE_DACL_PROTECTED))
        goto done;
    if (!acl || !IsValidAcl(acl) || acl->AceCount!=n || n>3) goto done;
    for(i=0;i<n;i++) {
        ACCESS_ALLOWED_ACE *a=NULL;
        PSID sid;
        if (!GetAce(acl,i,(void **)&a) || !a ||
            a->Header.AceType!=ACCESS_ALLOWED_ACE_TYPE || a->Header.AceFlags ||
            a->Header.AceSize<offsetof(ACCESS_ALLOWED_ACE,SidStart)+8u) goto done;
        sid=&a->SidStart;
        if (8u+4u*((const BYTE *)sid)[1] >
            (size_t)a->Header.AceSize - offsetof(ACCESS_ALLOWED_ACE,SidStart) ||
            !IsValidSid(sid)) goto done;
        for(j=0;j<n;j++) {
            if (!(grant&(1u<<j)) && a->Mask==expected[j].mask &&
                EqualSid(sid,expected[j].who)) break;
        }
        if(j==n) goto done;
        grant|=1u<<j;
    }
    ok=TRUE;
done:
    if (sd && LocalFree(sd)!=NULL) ok=FALSE;
    return ok;
}



#ifdef DF_INERT_OWNER_BUILD
#error This translation unit is ordinary worker only.
#endif
static volatile LONG entered;
static HANDLE retained_self_query;
static struct {
    Identity me;
    BYTE attempt[32],release[32];
    enum df_nc05_dual_role_r1 role;
    BOOL accepted;
} gate;

BOOL df_dual_inert_stage_matches_plan_r2(enum df_nc05_dual_role_r1 role,
    const struct df_nc05_dual_witness_plan_r1 *plan) {
    if (!gate.accepted || gate.role!=role || !plan) return FALSE;
    return !memcmp(gate.attempt,plan->attempt,32) && !memcmp(gate.release,plan->release,32) &&
        !memcmp(&gate.me,role==DF_DUAL_SERVER?&plan->controller:&plan->executor,sizeof(gate.me));
}
BOOL df_dual_inert_stage_wait_r2(enum df_nc05_dual_role_r1 role) {
    HANDLE mine=NULL,thread=NULL,h[COUNT]={0},go=NULL;
    const struct df_dual_inert_seed_r2 *view=NULL;
    struct df_dual_inert_offer_r2 *offer=NULL;
    struct df_dual_inert_seed_r2 seed;
    Identity me;
    PSID owner=NULL;
    struct allowed allow[3];
    unsigned slot,j;
    FILETIME s_birth;
    DWORD sup_session=0,m;
    ULONGLONG now=GetTickCount64(),cap=now+DF_INERT_BOOT_MAX_MS_R2;
    BOOL ok=FALSE;
    if (InterlockedCompareExchange(&entered,1,0) || cap<=now ||
        (role!=DF_DUAL_SERVER && role!=DF_DUAL_CLIENT) || !fixed_owner(&owner)) return FALSE;
    if (OpenThreadToken(GetCurrentThread(),TOKEN_QUERY,TRUE,&thread)) {
        (void)CloseHandle(thread); goto done;
    }
    if (GetLastError()!=ERROR_NO_TOKEN ||
        !OpenProcessToken(GetCurrentProcess(),TOKEN_QUERY,&mine) ||
        !snap(GetCurrentProcess(),mine,&me) || EqualSid(owner,me.sid)) goto done;
    slot=role==DF_DUAL_SERVER ? 0u : 1u;
    allow[0]=allowed_pair(owner,EVENT_ALL_ACCESS); allow[1].who=me.sid;
    h[PUBLISHED]=OpenEventW(role_access[PUBLISHED],FALSE,object_names[slot][PUBLISHED]);
    allow[1].mask=role_access[PUBLISHED];
    if (!valid(h[PUBLISHED]) || !verify_object(h[PUBLISHED],owner,allow,2) ||
        !(m=wait_ms(cap)) || WaitForSingleObject(h[PUBLISHED],m)!=WAIT_OBJECT_0) goto done;
    h[SEED]=OpenFileMappingW(role_access[SEED],FALSE,object_names[slot][SEED]);
    allow[0].mask=FILE_MAP_ALL_ACCESS; allow[1].mask=role_access[SEED];
    /* Full exact DACL before mapping or reading any authoritative bytes. */
    if (!valid(h[SEED]) || !verify_object(h[SEED],owner,allow,2)) goto done;
    view=(const struct df_dual_inert_seed_r2 *)MapViewOfFile(h[SEED],FILE_MAP_READ,0,0,sizeof(seed));
    if (!view) goto done;
    memcpy(&seed,view,sizeof(seed));
    if (memcmp(seed.tag,magic,sizeof(magic)) || seed.role!=(DWORD)role ||
        !df_dual_nonzero_r1(seed.challenge) || !df_dual_nonzero_r1(seed.attempt) ||
        !df_dual_nonzero_r1(seed.release) || !df_dual_nonzero_r1(seed.host_epoch) ||
        !df_dual_nonzero_r1(seed.generation) ||
        seed.role_pid!=me.process_id || seed.session!=me.session_id ||
        seed.sid_size!=me.sid_size || memcmp(seed.role_sid,me.sid,me.sid_size) ||
        !same_birth(seed.role_birth,me.process_birth) ||
        !safe_sid(seed.peer_sid,seed.peer_sid_size) || EqualSid(seed.peer_sid,me.sid) ||
        EqualSid(seed.peer_sid,owner) || !left(seed.expires) ||
        !valid(seed.supervisor_ref) || seed.supervisor_pid==me.process_id ||
        GetProcessId(seed.supervisor_ref)!=seed.supervisor_pid ||
        !birth(seed.supervisor_ref,&s_birth) || !same_birth(s_birth,seed.supervisor_birth) ||
        !ProcessIdToSessionId(seed.supervisor_pid,&sup_session) || sup_session!=seed.session ||
        WaitForSingleObject(seed.supervisor_ref,0)!=WAIT_TIMEOUT) goto done;

    go=OpenEventW(SYNCHRONIZE|READ_CONTROL,FALSE,go_name);
    allow[0].mask=EVENT_ALL_ACCESS; allow[1].mask=SYNCHRONIZE|READ_CONTROL;
    allow[2]=allowed_pair(seed.peer_sid,SYNCHRONIZE|READ_CONTROL);
    if (!valid(go) || !verify_object(go,owner,allow,3) || WaitForSingleObject(go,0)!=WAIT_TIMEOUT)
        goto done;
    h[OFFERED]=OpenEventW(role_access[OFFERED],FALSE,object_names[slot][OFFERED]);
    allow[1].mask=role_access[OFFERED];
    if (!valid(h[OFFERED]) || !verify_object(h[OFFERED],owner,allow,2)) goto done;
    h[OFFER]=OpenFileMappingW(role_access[OFFER],FALSE,object_names[slot][OFFER]);
    allow[0].mask=FILE_MAP_ALL_ACCESS; allow[1].mask=role_access[OFFER];
    if (!valid(h[OFFER]) || !verify_object(h[OFFER],owner,allow,2)) goto done;
    offer=(struct df_dual_inert_offer_r2 *)MapViewOfFile(h[OFFER],FILE_MAP_WRITE,0,0,sizeof(*offer));
    if (!offer || !left(cap) || !left(seed.expires) || memcmp(view,&seed,sizeof(seed))) goto done;
    memset(offer,0,sizeof(*offer));
    memcpy(offer->challenge,seed.challenge,sizeof(seed.challenge));
    memcpy(offer->attempt,seed.attempt,32);memcpy(offer->release,seed.release,32);
    memcpy(offer->host_epoch,seed.host_epoch,32);memcpy(offer->generation,seed.generation,32);
    offer->role=(DWORD)role;
    memcpy(&offer->identity,&me,sizeof(me));
    offer->self_query=mine;
    MemoryBarrier(); /* immutable from this worker after notifying once */
    if (!SetEvent(h[OFFERED])) goto done;
    m=wait_ms(seed.expires);
    if (m>wait_ms(cap)) m=wait_ms(cap);
    if (!m || WaitForSingleObject(go,m)!=WAIT_OBJECT_0 ||
        !left(seed.expires) || !left(cap) ||
        memcmp(&seed,view,sizeof(seed)) ||
        WaitForSingleObject(seed.supervisor_ref,0)!=WAIT_TIMEOUT) goto done;
    allow[0].mask=FILE_MAP_ALL_ACCESS;allow[1].mask=role_access[SEED];
    if (!verify_object(h[SEED],owner,allow,2)) goto done;
    allow[0].mask=EVENT_ALL_ACCESS;allow[1].mask=SYNCHRONIZE|READ_CONTROL;
    if (!verify_object(go,owner,allow,3)) goto done;
    memcpy(gate.attempt,seed.attempt,32);memcpy(gate.release,seed.release,32);
    memcpy(&gate.me,&me,sizeof(me));gate.role=role;
    retained_self_query=mine; mine=NULL; /* held until dedicated process exit */
    ok=retained_self_query!=NULL;
done:
    if (offer && !UnmapViewOfFile(offer)) ok=FALSE;
    if (view && !UnmapViewOfFile(view)) ok=FALSE;
    for(j=0;j<COUNT;j++) if (valid(h[j]) && !CloseHandle(h[j])) ok=FALSE;
    if (valid(go) && !CloseHandle(go)) ok=FALSE;
    if (valid(mine) && !CloseHandle(mine)) ok=FALSE;
    if (owner && LocalFree(owner)) ok=FALSE;
    gate.accepted=ok;
    return ok;
}
