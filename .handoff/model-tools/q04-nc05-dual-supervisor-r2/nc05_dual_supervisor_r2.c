/* Test only. Build this TU instead of separately compiling #32 publisher.
 * Reuse its exact private Owner SID, descriptor verification, two-plan
 * publisher, readiness event and retirement. No worker or role entry linked. */
#include "nc05_dual_supervisor_r2.h"
#include "nc05_dual_primary_assoc_r1.h"
#define DF_DUAL_CARRIER_PUBLISHER_BUILD 1
#include "nc05_dual_test_carrier_r1.c"

/* Fixed names and token snapshot logic from paired inert worker R2. */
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

typedef struct df_dual_inert_seed_r2 Seed;
typedef struct df_dual_inert_offer_r2 Offer;
typedef struct df_nc05_dual_witness_plan_r1 Plan;
enum { NEW_STAGE, BUSY_STAGE, PREPARED_STAGE, SPENT_STAGE, RETIRED_STAGE };
static volatile LONG phase;
static struct {
    struct df_dual_roster_r2 roster;
    struct df_dual_owned_r2 child[2];
    struct df_dual_loans_r2 loans[2];
    Seed seed[2];
    Offer offer[2];
    HANDLE obj[2][COUNT], go;
    ULONGLONG limit;
    BOOL published;
} run;
static DWORD budget(ULONGLONG end) {
    ULONGLONG now=GetTickCount64();
    return now<end && end-now<=DF_INERT_BOOT_MAX_MS_R2 ? (DWORD)(end-now) : 0;
}
static BOOL exclusive(HANDLE h) {
    DWORD flags=0;
    return valid(h) && GetHandleInformation(h,&flags) && !(flags&HANDLE_FLAG_INHERIT);
}
static BOOL genuine(PSID owner) {
    DWORD session=0;
    HANDLE t=NULL;
    if (OpenThreadToken(GetCurrentThread(),TOKEN_QUERY,TRUE,&t)) {
        (void)CloseHandle(t); return FALSE;
    }
    return GetLastError()==ERROR_NO_TOKEN && actual_owner(owner) &&
        ProcessIdToSessionId(GetProcessId(GetCurrentProcess()),&session) &&
        session && session==run.roster.session;
}
static HANDLE fresh(PSID owner,const wchar_t *name,DWORD bytes,struct allowed *aces,unsigned n) {
    union { ACL acl; BYTE b[sizeof(ACL)+3*(sizeof(ACCESS_ALLOWED_ACE)+SECURITY_MAX_SID_SIZE)]; } d;
    SECURITY_DESCRIPTOR sd;
    SECURITY_ATTRIBUTES sa={(DWORD)sizeof(sa),&sd,FALSE};
    HANDLE h;
    unsigned k;
    if(!InitializeAcl(&d.acl,(DWORD)sizeof(d),ACL_REVISION)) return NULL;
    for(k=0;k<n;k++)
        if(!AddAccessAllowedAce(&d.acl,ACL_REVISION,aces[k].mask,aces[k].who)) return NULL;
    if(!InitializeSecurityDescriptor(&sd,SECURITY_DESCRIPTOR_REVISION) ||
        !SetSecurityDescriptorOwner(&sd,owner,FALSE) ||
        !SetSecurityDescriptorDacl(&sd,TRUE,&d.acl,FALSE) ||
        !SetSecurityDescriptorControl(&sd,SE_DACL_PROTECTED,SE_DACL_PROTECTED) ||
        !IsValidSecurityDescriptor(&sd) || !budget(run.limit)) return NULL;
    SetLastError(ERROR_SUCCESS);
    h=bytes ? CreateFileMappingW(INVALID_HANDLE_VALUE,&sa,PAGE_READWRITE,0,bytes,name)
            : CreateEventW(&sa,TRUE,FALSE,name);
    if(!valid(h)) return NULL;
    if(GetLastError()==ERROR_ALREADY_EXISTS || !exclusive(h) || !verify_object(h,owner,aces,n)) {
        (void)CloseHandle(h); return NULL;
    }
    return h;
}
static BOOL stage_objects(PSID owner,BOOL create) {
    unsigned i,j;
    struct allowed a[3];
    for(i=0;i<2;i++) for(j=0;j<COUNT;j++) {
        DWORD bytes=j==SEED?(DWORD)sizeof(Seed):j==OFFER?(DWORD)sizeof(Offer):0;
        a[0]=allow(owner,bytes?FILE_MAP_ALL_ACCESS:EVENT_ALL_ACCESS);
        a[1]=allow(run.roster.sid[i],role_access[j]);
        if(create) run.obj[i][j]=fresh(owner,object_names[i][j],bytes,a,2);
        if(!valid(run.obj[i][j]) || (!create && !verify_object(run.obj[i][j],owner,a,2)))
            return FALSE;
    }
    a[0]=allow(owner,EVENT_ALL_ACCESS);
    for(i=0;i<2;i++) a[i+1]=allow(run.roster.sid[i],SYNCHRONIZE|READ_CONTROL);
    if(create) run.go=fresh(owner,go_name,0,a,3);
    return valid(run.go) && (create || verify_object(run.go,owner,a,3)) &&
        WaitForSingleObject(run.go,0)==WAIT_TIMEOUT;
}
static BOOL drop_objects(void) {
    unsigned i,j;
    BOOL ok=TRUE;
    for(i=0;i<2;i++) for(j=0;j<COUNT;j++)
        if(valid(run.obj[i][j]) && !CloseHandle(run.obj[i][j])) ok=FALSE;
    if(valid(run.go) && !CloseHandle(run.go)) ok=FALSE;
    return ok;
}
enum df_dual_stage_result_r2 df_dual_prepare_r2(void) {
    struct df_dual_roster_r2 *r=&run.roster;
    ULONGLONG start=GetTickCount64();
    PSID owner=NULL;
    BOOL ok=FALSE;
    unsigned i;
    if(InterlockedCompareExchange(&phase,BUSY_STAGE,NEW_STAGE)!=NEW_STAGE) return DF_DUAL_HOLD;
    run.limit=start+DF_INERT_BOOT_MAX_MS_R2;
    if(run.limit<=start || !fixed_owner(&owner) ||
        df_dual_roster_current_r2(run.limit,r)!=TRUE || !genuine(owner) ||
        !df_dual_nonzero_r1(r->attempt) || !df_dual_nonzero_r1(r->release) ||
        !df_dual_nonzero_r1(r->generation) || !df_dual_nonzero_r1(r->host_epoch) ||
        !memcmp(r->challenge[0],r->challenge[1],32)) goto done;
    if(r->expires<run.limit) run.limit=r->expires;
    for(i=0;i<2;i++)
        if(!df_dual_nonzero_r1(r->challenge[i]) || !safe_sid(r->sid[i],r->sid_size[i]) ||
           EqualSid(owner,r->sid[i])) goto done;
    ok=!EqualSid(r->sid[0],r->sid[1]) && stage_objects(owner,TRUE) && budget(run.limit);
done:
    if(owner && LocalFree(owner)) ok=FALSE;
    if(!ok) (void)drop_objects();
    InterlockedExchange(&phase,ok?PREPARED_STAGE:RETIRED_STAGE);
    return ok?DF_DUAL_PREPARED:DF_DUAL_HOLD;
}
static BOOL live(unsigned i) {
    struct df_dual_owned_r2 *p=&run.child[i];
    FILETIME born;
    DWORD sess=0;
    return exclusive(p->process) && valid(p->supervisor_ref) &&
        p->pid && p->pid!=GetProcessId(GetCurrentProcess()) &&
        GetProcessId(p->process)==p->pid && birth(p->process,&born) && same_birth(born,p->birth) &&
        ProcessIdToSessionId(p->pid,&sess) && sess==run.roster.session &&
        WaitForSingleObject(p->process,0)==WAIT_TIMEOUT;
}
static BOOL stamp(unsigned i) {
    struct df_dual_roster_r2 *r=&run.roster;
    Seed *s=&run.seed[i], *view;
    memcpy(s->challenge,r->challenge[i],32);memcpy(s->tag,magic,8);
    memcpy(s->attempt,r->attempt,32);memcpy(s->release,r->release,32);
    memcpy(s->host_epoch,r->host_epoch,32);memcpy(s->generation,r->generation,32);
    s->role=i+1u;s->role_pid=run.child[i].pid;s->role_birth=run.child[i].birth;
    s->supervisor_pid=GetProcessId(GetCurrentProcess());
    s->supervisor_ref=run.child[i].supervisor_ref;
    s->session=r->session;s->expires=run.limit;
    s->sid_size=r->sid_size[i];s->peer_sid_size=r->sid_size[1u-i];
    memcpy(s->role_sid,r->sid[i],s->sid_size);memcpy(s->peer_sid,r->sid[1u-i],s->peer_sid_size);
    if(!birth(GetCurrentProcess(),&s->supervisor_birth)) return FALSE;
    view=(Seed*)MapViewOfFile(run.obj[i][SEED],FILE_MAP_WRITE,0,0,sizeof(*s));
    if(!view) return FALSE;
    memcpy(view,s,sizeof(*s));MemoryBarrier();
    return UnmapViewOfFile(view);
}
static BOOL inspect(unsigned i,BOOL first) {
    Seed *s=&run.seed[i];
    Offer *o=&run.offer[i];
    const void *view;
    BOOL ok;
    view=MapViewOfFile(run.obj[i][SEED],FILE_MAP_READ,0,0,sizeof(*s));
    if(!view) return FALSE;
    ok=!memcmp(view,s,sizeof(*s));
    if(!UnmapViewOfFile(view)||!ok) return FALSE;
    view=MapViewOfFile(run.obj[i][OFFER],FILE_MAP_READ,0,0,sizeof(*o));
    if(!view) return FALSE;
    if(first) memcpy(o,view,sizeof(*o));
    ok=!memcmp(o,view,sizeof(*o));
    return UnmapViewOfFile(view) && ok && valid(o->self_query) && o->role==s->role &&
        !memcmp(o->challenge,s->challenge,32) && !memcmp(o->attempt,s->attempt,32) &&
        !memcmp(o->host_epoch,s->host_epoch,32) && !memcmp(o->release,s->release,32) &&
        !memcmp(o->generation,s->generation,32) && o->identity.process_id==s->role_pid &&
        same_birth(o->identity.process_birth,s->role_birth) &&
        o->identity.session_id==s->session && o->identity.sid_size==s->sid_size &&
        !memcmp(o->identity.sid,s->role_sid,s->sid_size);
}
static BOOL corroborate(PSID owner,ULONGLONG limit) {
    unsigned i;
    Identity observed;
    if(!budget(limit) || !genuine(owner) || !stage_objects(owner,FALSE) ||
       df_dual_custody_current_r2(&run.roster,run.child,run.offer,run.loans,limit)!=TRUE) return FALSE;
    for(i=0;i<2;i++) {
        struct df_dual_loans_r2 *l=&run.loans[i];
        if(!exclusive(l->primary_query) || !valid(l->peer_process) || !valid(l->peer_query) ||
            l->peer_process==l->peer_query || l->peer_process==run.offer[i].self_query ||
            l->peer_query==run.offer[i].self_query ||
            l->peer_process==run.child[i].supervisor_ref || l->peer_query==run.child[i].supervisor_ref ||
            !inspect(i,FALSE) || !live(i) || !snap(run.child[i].process,l->primary_query,&observed) ||
            memcmp(&observed,&run.offer[i].identity,sizeof(observed)) ||
            df_dual_compare_current_primary_r1(&run.child[i],l->primary_query,limit,NULL)!=
                DF_DUAL_ASSOC_MATCH_R1) return FALSE;
    }
    return budget(limit)!=0;
}
static BOOL collect(PSID owner) {
    HANDLE events[2]={run.obj[0][OFFERED],run.obj[1][OFFERED]};
    DWORD ms;
    if(!budget(run.limit) || !genuine(owner) || !stage_objects(owner,FALSE) ||
        df_dual_owned_pair_r2(&run.roster,run.limit,run.child)!=TRUE ||
        run.child[0].pid==run.child[1].pid || !live(0) || !live(1) ||
        !stamp(0) || !stamp(1) || !budget(run.limit) ||
        WaitForSingleObject(events[0],0)!=WAIT_TIMEOUT ||
        WaitForSingleObject(events[1],0)!=WAIT_TIMEOUT ||
        !SetEvent(run.obj[0][PUBLISHED]) || !SetEvent(run.obj[1][PUBLISHED]) ||
        !(ms=budget(run.limit)) || WaitForMultipleObjects(2,events,TRUE,ms)!=WAIT_OBJECT_0 ||
        !budget(run.limit) || !live(0) || !live(1) || !inspect(0,TRUE) || !inspect(1,TRUE) ||
        df_dual_bind_held_pair_r2(&run.roster,run.child,run.offer,run.limit,run.loans)!=TRUE ||
        run.loans[0].primary_query==run.loans[1].primary_query) return FALSE;
    return corroborate(owner,run.limit);
}
enum df_dual_stage_result_r2 df_dual_pair_once_r2(void) {
    PSID owner=NULL;
    Plan p[2];
    unsigned i;
    ULONGLONG now,limit;
    enum df_dual_stage_result_r2 result=DF_DUAL_HOLD;
    if(InterlockedCompareExchange(&phase,BUSY_STAGE,PREPARED_STAGE)!=PREPARED_STAGE) return result;
    if(!fixed_owner(&owner) || !collect(owner)) goto done;
    /* No handshake time spent on ordinary startup or waiting for both offers. */
    now=GetTickCount64();limit=now+2000u;
    if(limit<=now) goto done;
    if(run.roster.expires<limit) limit=run.roster.expires;
    memset(p,0,sizeof(p));
    for(i=0;i<2;i++) {
        p[i].controller=run.offer[0].identity;p[i].executor=run.offer[1].identity;
        memcpy(p[i].attempt,run.roster.attempt,32);memcpy(p[i].release,run.roster.release,32);
        p[i].deadline=limit;p[i].held_peer_process=run.loans[i].peer_process;
        p[i].held_peer_primary_query=run.loans[i].peer_query;
    }
    if(!budget(run.limit) || !df_nc05_dual_test_publish_once_r1(&p[0],&p[1])) goto done;
    run.published=TRUE;
    if(!corroborate(owner,limit) || !budget(run.limit) || !remaining(limit)) goto done;
    result=DF_DUAL_GO_UNKNOWN;
    if(SetEvent(run.go)) result=DF_DUAL_GO_SIGNALED;
done:
    if(owner) (void)LocalFree(owner);
    InterlockedExchange(&phase,SPENT_STAGE);
    return result;
}
BOOL df_dual_retire_once_r2(void) {
    BOOL ok;
    if(InterlockedCompareExchange(&phase,BUSY_STAGE,SPENT_STAGE)!=SPENT_STAGE) return FALSE;
    if(df_dual_exits_preserved_r2(&run.roster)!=TRUE) {
        InterlockedExchange(&phase,SPENT_STAGE); return FALSE;
    }
    ok=!run.published || df_nc05_dual_test_release_r1();
    if(!drop_objects()) ok=FALSE;
    InterlockedExchange(&phase,RETIRED_STAGE);
    return ok;
}
