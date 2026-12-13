/* Test-only narrow kernel carrier. No production roots, no passwords, no
 * launching/duplicate/open process by PID, no service or filesystem ACL.
 * Private build owner literal is an individually enrolled local user SID.
 * Do not define an example SID for a real run. */
#include "nc05_dual_test_carrier_r1.h"
#include "nc05_dual_witness_policy_r1.h"
#include <aclapi.h>
#include <sddl.h>
#include <string.h>
#include <stddef.h>
#include <stdint.h>

#ifndef DF_DUAL_OWNER_SID_W
#error Private fixed Owner verifier SID required in this test-only build.
#endif
#ifndef _WIN64
#error This witness-carrier record is for native x64 Windows only.
#endif

enum { SERVER_SLOT=0, CLIENT_SLOT=1, READY_SLOT=2, N_SLOT=3 };
static const wchar_t *const objects[N_SLOT]={
    L"Local\\DistillFlow.NC05.DualWitness.Server.R1",
    L"Local\\DistillFlow.NC05.DualWitness.Client.R1",
    L"Local\\DistillFlow.NC05.DualWitness.Ready.R1"
};
static const BYTE carrier_magic[8]={'N','C','0','5','D','W','T','1'};
static const DWORD read_map=FILE_MAP_READ|READ_CONTROL;
static const DWORD ready_mod=EVENT_MODIFY_STATE|READ_CONTROL;
static const DWORD ready_wait=SYNCHRONIZE|READ_CONTROL;

static BOOL valid(HANDLE h) { return h && h!=INVALID_HANDLE_VALUE; }
static DWORD remaining(ULONGLONG end) {
    ULONGLONG now=GetTickCount64();
    return end>now && end-now<=2000u ? (DWORD)(end-now) : 0;
}

static BOOL fixed_owner(PSID *out) {
    if (!ConvertStringSidToSidW(DF_DUAL_OWNER_SID_W,out)) return FALSE;
    if (IsValidSid(*out) && *GetSidSubAuthorityCount(*out)==5u &&
        *GetSidSubAuthority(*out,0)==21u) return TRUE;
    (void)LocalFree(*out); *out=NULL;
    return FALSE;
}

struct allowed { PSID who; DWORD mask; };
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
    /* First pass with zero entries requested checks only owner/control; second
     * always checks an exact explicit ACL before any handle is accepted. */
    if (!n) { ok=TRUE; goto done; }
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

#ifndef DF_DUAL_CARRIER_PUBLISHER_BUILD
static struct {
    HANDLE view_object,event;
    const df_nc05_dual_carrier_record_r1 *view;
    df_nc05_dual_carrier_record_r1 snapshot;
    DWORD role;
    BOOL announced;
} input;
static volatile LONG used;

BOOL df_nc05_protected_dual_witness_begin_r1(enum df_nc05_dual_role_r1 role,ULONGLONG deadline,
    struct df_nc05_dual_witness_plan_r1 *out) {
    PSID owner=NULL, serv, cli, mine;
    struct allowed map_acl[2], event_acl[3];
    BOOL ok=FALSE;
    if (!out) return FALSE;
    memset(out,0,sizeof(*out));
    if (InterlockedCompareExchange(&used,1,0) || !remaining(deadline) ||
        (role!=DF_DUAL_SERVER && role!=DF_DUAL_CLIENT) || !fixed_owner(&owner)) return FALSE;
    input.view_object=OpenFileMappingW(read_map,FALSE,objects[role==DF_DUAL_SERVER ? SERVER_SLOT : CLIENT_SLOT]);
    if (!valid(input.view_object) || !verify_object(input.view_object,owner,NULL,0)) goto done;
    input.view=(const df_nc05_dual_carrier_record_r1 *)MapViewOfFile(
        input.view_object,FILE_MAP_READ,0,0,sizeof(input.snapshot));
    if (!input.view) goto done;
    memcpy(&input.snapshot,input.view,sizeof(input.snapshot));
    if (memcmp(input.snapshot.magic,carrier_magic,sizeof(carrier_magic)) ||
        input.snapshot.size!=(DWORD)sizeof(input.snapshot) || input.snapshot.role!=(DWORD)role ||
        !df_dual_plan_scope_r1(&input.snapshot.plan,GetTickCount64(),deadline)) goto done;
    serv=input.snapshot.plan.controller.sid;
    cli=input.snapshot.plan.executor.sid;
    mine=role==DF_DUAL_SERVER ? serv : cli;
    if (!IsValidSid(serv) || !IsValidSid(cli) || EqualSid(serv,owner) || EqualSid(cli,owner) ||
        EqualSid(serv,cli)) goto done;
    map_acl[0]=allow(owner,FILE_MAP_ALL_ACCESS);
    map_acl[1]=allow(mine,read_map);
    if (!verify_object(input.view_object,owner,map_acl,2)) goto done;
    input.event=OpenEventW(role==DF_DUAL_SERVER ? ready_mod : ready_wait,FALSE,objects[READY_SLOT]);
    event_acl[0]=allow(owner,EVENT_ALL_ACCESS);
    event_acl[1]=allow(serv,ready_mod);
    event_acl[2]=allow(cli,ready_wait);
    if (!valid(input.event) || !verify_object(input.event,owner,event_acl,3) ||
        !remaining(input.snapshot.plan.deadline) ||
        memcmp(&input.snapshot,input.view,sizeof(input.snapshot))) goto done;
    input.role=(DWORD)role;
    memcpy(out,&input.snapshot.plan,sizeof(*out));
    ok=TRUE;
done:
    if (owner) (void)LocalFree(owner);
    if (!ok) {
        if (input.view) (void)UnmapViewOfFile(input.view);
        if (valid(input.view_object)) (void)CloseHandle(input.view_object);
        if (valid(input.event)) (void)CloseHandle(input.event);
        memset(&input,0,sizeof(input));
    }
    /* A successful role owns only carrier reader objects through its
     * dedicated process exit. It never publishes or changes its mapping. */
    return ok;
}

BOOL df_nc05_protected_dual_witness_confirm_r1(enum df_nc05_dual_role_r1 role,
    const struct df_nc05_dual_witness_plan_r1 *held,HANDLE channel,BOOL readiness) {
    DWORD left;
    if (!held || input.role!=(DWORD)role || !input.view ||
        memcmp(held,&input.snapshot.plan,sizeof(*held)) ||
        memcmp(&input.snapshot,input.view,sizeof(input.snapshot)) ||
        !(left=remaining(held->deadline))) return FALSE;
    if (readiness) {
        if (role==DF_DUAL_SERVER) {
            if (input.announced || !valid(channel) || !SetEvent(input.event)) return FALSE;
            input.announced=TRUE;
        } else if (valid(channel) ||
            WaitForSingleObject(input.event,left)!=WAIT_OBJECT_0) return FALSE;
    } else if (!valid(channel)) {
        return FALSE;
    }
    return remaining(held->deadline)!=0 &&
        !memcmp(&input.snapshot,input.view,sizeof(input.snapshot));
}

#else
static HANDLE output[N_SLOT];
static volatile LONG used;
static BOOL actual_owner(PSID owner) {
    HANDLE token=NULL;
    union { TOKEN_USER user; BYTE bytes[1024]; } buf;
    DWORD got=0;
    BOOL yes=FALSE;
    if (!OpenProcessToken(GetCurrentProcess(),TOKEN_QUERY,&token)) return FALSE;
    if (GetTokenInformation(token,TokenUser,&buf,(DWORD)sizeof(buf),&got) &&
        got >= sizeof(TOKEN_USER) && got <= sizeof(buf.bytes) && buf.user.User.Sid) {
        const uintptr_t addr=(uintptr_t)buf.user.User.Sid, start=(uintptr_t)buf.bytes;
        if (addr>=start && addr-start<=(size_t)got &&
            (size_t)got-(addr-start)>=8 &&
            8u+4u*((const BYTE *)buf.user.User.Sid)[1]<= (size_t)got-(addr-start) &&
            IsValidSid(buf.user.User.Sid))
            yes=EqualSid(buf.user.User.Sid,owner);
    }
    return CloseHandle(token) && yes;
}

static HANDLE create_slot(unsigned slot,PSID owner,const struct allowed *expected,unsigned n) {
    union { ACL h; BYTE b[sizeof(ACL)+3*(sizeof(ACCESS_ALLOWED_ACE)+SECURITY_MAX_SID_SIZE)]; } acl;
    SECURITY_DESCRIPTOR sd;
    SECURITY_ATTRIBUTES sa={(DWORD)sizeof(sa),&sd,FALSE};
    HANDLE h;
    unsigned i;
    if (!InitializeAcl(&acl.h,(DWORD)sizeof(acl),ACL_REVISION)) return NULL;
    for(i=0;i<n;i++) if (!AddAccessAllowedAce(&acl.h,ACL_REVISION,expected[i].mask,expected[i].who))
        return NULL;
    if (!InitializeSecurityDescriptor(&sd,SECURITY_DESCRIPTOR_REVISION) ||
        !SetSecurityDescriptorOwner(&sd,owner,FALSE) ||
        !SetSecurityDescriptorDacl(&sd,TRUE,&acl.h,FALSE) ||
        !SetSecurityDescriptorControl(&sd,SE_DACL_PROTECTED,SE_DACL_PROTECTED) ||
        !IsValidSecurityDescriptor(&sd)) return NULL;
    SetLastError(ERROR_SUCCESS);
    if (slot==READY_SLOT)
        h=CreateEventW(&sa,TRUE,FALSE,objects[slot]);
    else
        h=CreateFileMappingW(INVALID_HANDLE_VALUE,&sa,PAGE_READWRITE,0,
            (DWORD)sizeof(df_nc05_dual_carrier_record_r1),objects[slot]);
    if (!valid(h)) return NULL;
    if (GetLastError()==ERROR_ALREADY_EXISTS || !verify_object(h,owner,expected,n)) {
        (void)CloseHandle(h); return NULL;
    }
    return h;
}
static BOOL copy_slot(unsigned slot,enum df_nc05_dual_role_r1 r,
                      const struct df_nc05_dual_witness_plan_r1 *p) {
    df_nc05_dual_carrier_record_r1 *view=(df_nc05_dual_carrier_record_r1 *)
        MapViewOfFile(output[slot],FILE_MAP_WRITE,0,0,sizeof(*view));
    if (!view) return FALSE;
    memset(view,0,sizeof(*view));
    memcpy(view->magic,carrier_magic,sizeof(view->magic));
    view->size=(DWORD)sizeof(*view);
    view->role=(DWORD)r;
    memcpy(&view->plan,p,sizeof(*p));
    MemoryBarrier();
    return UnmapViewOfFile(view);
}
BOOL df_nc05_dual_test_release_r1(void) {
    unsigned i;
    BOOL ok=TRUE;
    for(i=0;i<N_SLOT;i++) {
        if (valid(output[i]) && !CloseHandle(output[i])) ok=FALSE;
        output[i]=NULL;
    }
    return ok;
}

BOOL df_nc05_dual_test_publish_once_r1(const struct df_nc05_dual_witness_plan_r1 *s,
                                      const struct df_nc05_dual_witness_plan_r1 *c) {
    PSID owner=NULL,serv,exe;
    struct allowed a[3];
    const ULONGLONG start=GetTickCount64(), bound=start+2000u;
    BOOL ok=FALSE;
    if (InterlockedCompareExchange(&used,1,0) || bound<=start || !fixed_owner(&owner)) return FALSE;
    if (!actual_owner(owner) || !df_dual_plan_scope_r1(s,start,bound) ||
        !df_dual_plan_scope_r1(c,start,bound) || s->deadline!=c->deadline ||
        s->controller.session_id!=s->executor.session_id ||
        memcmp(&s->controller,&c->controller,sizeof(s->controller)) ||
        memcmp(&s->executor,&c->executor,sizeof(s->executor)) ||
        memcmp(s->release,c->release,sizeof(s->release)) || memcmp(s->attempt,c->attempt,sizeof(s->attempt)))
        goto done;
    serv=(PSID)s->controller.sid; exe=(PSID)s->executor.sid;
    if (!IsValidSid(serv) || !IsValidSid(exe) || EqualSid(serv,owner) || EqualSid(exe,owner) ||
        EqualSid(serv,exe)) goto done;
    a[0]=allow(owner,FILE_MAP_ALL_ACCESS);
    a[1]=allow(serv,read_map);
    output[SERVER_SLOT]=create_slot(SERVER_SLOT,owner,a,2);
    a[1]=allow(exe,read_map);
    output[CLIENT_SLOT]=create_slot(CLIENT_SLOT,owner,a,2);
    a[0]=allow(owner,EVENT_ALL_ACCESS);
    a[1]=allow(serv,ready_mod);
    a[2]=allow(exe,ready_wait);
    output[READY_SLOT]=create_slot(READY_SLOT,owner,a,3);
    if (!valid(output[SERVER_SLOT]) || !valid(output[CLIENT_SLOT]) || !valid(output[READY_SLOT]) ||
        !copy_slot(SERVER_SLOT,DF_DUAL_SERVER,s) || !copy_slot(CLIENT_SLOT,DF_DUAL_CLIENT,c)) goto done;
    /* Roles must still be inert; approved orchestration starts exactly once
     * only after this all-or-HOLD publication returns TRUE. */
    ok=remaining(s->deadline)!=0;
done:
    if (owner) (void)LocalFree(owner);
    if (!ok) (void)df_nc05_dual_test_release_r1();
    return ok;
}
#endif
