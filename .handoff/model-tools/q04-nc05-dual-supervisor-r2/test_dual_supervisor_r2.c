/* Isolated in-memory declarations only. No Windows execution or real handles. */
#if defined(_WIN32) || !defined(__linux__) || !defined(DF_ONLY_SYNTHETIC)
#error synthetic linux fixture only
#endif
#include <assert.h>
#include <stdlib.h>
#include "nc05_dual_supervisor_r2.c"

typedef struct {
    union { ACL acl; BYTE data[256]; } permissions;
    union { uintptr_t pad; BYTE view[1024]; } store;
    BOOL set,closed;
} Slot;
static Slot slots[12];
static DWORD sid[3][7]={{1281,0,21,1,2,3,20},{1281,0,21,1,2,3,21},{1281,0,21,1,2,3,22}};
static int me,worker[2],selftoken,q[2],fresh_token[2],mode,signals,checks,issued,closed,started;
static int assoc_open,assoc_compare,assoc_close;
static DWORD err;
static ULONGLONG tick=10;
static ACL *last;
static int which(HANDLE h){return h==&worker[0]||h==&q[0]?0:1;}
LONG InterlockedCompareExchange(volatile LONG *p,LONG a,LONG b){LONG c=*p;if(c==b)*p=a;return c;}
LONG InterlockedExchange(volatile LONG *p,LONG a){LONG b=*p;*p=a;return b;}
DWORD GetLastError(void){return err;}
void SetLastError(DWORD e){err=e;}
ULONGLONG GetTickCount64(void){return tick;}
HANDLE GetCurrentProcess(void){return &me;}
HANDLE GetCurrentThread(void){return &me;}
DWORD GetProcessId(HANDLE h){return h==&me?11:20+which(h);}
BOOL GetProcessTimes(HANDLE h,FILETIME *b,FILETIME *x,FILETIME *y,FILETIME *z){
    assert(x&&y&&z);b->dwLowDateTime=GetProcessId(h)+100;b->dwHighDateTime=0;return TRUE;
}
BOOL ProcessIdToSessionId(DWORD pid,DWORD *s){*s=mode==4&&pid==21?2:1;return TRUE;}
BOOL GetHandleInformation(HANDLE h,DWORD*f){*f=mode==5&&h==&worker[1];return TRUE;}
BOOL OpenThreadToken(HANDLE h,DWORD n,BOOL a,HANDLE*t){
    assert(h&&n==8&&a&&t);err=ERROR_NO_TOKEN;return FALSE;
}
BOOL OpenProcessToken(HANDLE h,DWORD n,HANDLE*t){
    assert(t&&n==TOKEN_QUERY);
    if(h==&me){*t=&selftoken;return TRUE;}
    assert((h==&worker[0]||h==&worker[1])&&checks>0&&checks<=2&&signals==2);
    ++assoc_open;
    if(mode==25&&h==&worker[1]){err=ERROR_ACCESS_DENIED;return FALSE;}
    *t=&fresh_token[which(h)];return TRUE;
}
BOOL CompareObjectHandles(HANDLE a,HANDLE b){
    assert((a==&fresh_token[0]&&b==&q[0])||(a==&fresh_token[1]&&b==&q[1]));
    ++assoc_compare;
    return !(mode==26&&checks==2&&b==&q[1]);
}
BOOL GetTokenInformation(HANDLE h,TOKEN_INFORMATION_CLASS kind,void*out,DWORD n,DWORD*got){
    int i=which(h);
    *got=n; memset(out,0,n);
    switch(kind){
    case TokenUser:{
        TOKEN_USER *u=out;u->User.Sid=(BYTE*)out+sizeof(*u);
        memcpy(u->User.Sid,sid[h==&selftoken?0:i+1],28);break;
    }
    case TokenStatistics:{
        TOKEN_STATISTICS *s=out;s->TokenType=TokenPrimary;
        s->TokenId.LowPart=100+i;s->ModifiedId.LowPart=200+i;s->AuthenticationId.LowPart=300+i;
        break;
    }
    case TokenElevation:((TOKEN_ELEVATION*)out)->TokenIsElevated=mode==12;break;
    case TokenElevationType:*(TOKEN_ELEVATION_TYPE*)out=TokenElevationTypeDefault;break;
    case TokenSessionId:*(DWORD*)out=1;break;
    case TokenType:
        assert((h==&fresh_token[0]||h==&fresh_token[1])&&n==sizeof(TOKEN_TYPE));
        *(TOKEN_TYPE*)out=TokenPrimary;break;
    case TokenGroups:case TokenIsAppContainer:break;
    default:assert(0);
    }
    return TRUE;
}
BOOL IsWellKnownSid(PSID s,int n){assert(s&&n);return FALSE;}
BOOL IsValidSid(PSID s){return s && ((BYTE*)s)[1]==5;}
BOOL EqualSid(PSID a,PSID b){return !memcmp(a,b,28);}
BOOL ConvertStringSidToSidW(const wchar_t *s,PSID *out){assert(s);*out=sid[0];return TRUE;}
BYTE *GetSidSubAuthorityCount(PSID s){return (BYTE*)s+1;}
DWORD *GetSidSubAuthority(PSID s,DWORD i){return (DWORD*)s+2+i;}
void *LocalFree(void *p){assert(p);return NULL;}
BOOL InitializeAcl(ACL*a,DWORD n,DWORD rev){assert(n>=128&&rev==2);a->AceCount=0;last=a;return TRUE;}
BOOL AddAccessAllowedAce(ACL*a,DWORD rev,DWORD m,PSID s){
    assert(a==last&&rev==2&&a->AceCount<3);
    ACCESS_ALLOWED_ACE *e=(ACCESS_ALLOWED_ACE*)((BYTE*)a+8+36*a->AceCount++);
    e->Header.AceType=0;e->Header.AceFlags=0;e->Header.AceSize=36;
    e->Mask=m;memcpy(&e->SidStart,s,28);return TRUE;
}
BOOL InitializeSecurityDescriptor(SECURITY_DESCRIPTOR*d,DWORD rev){assert(d&&rev==1);return TRUE;}
BOOL SetSecurityDescriptorOwner(SECURITY_DESCRIPTOR*d,PSID s,BOOL x){assert(d&&EqualSid(s,sid[0])&&!x);return TRUE;}
BOOL SetSecurityDescriptorDacl(SECURITY_DESCRIPTOR*d,BOOL a,ACL*p,BOOL x){assert(d&&a&&p==last&&!x);return TRUE;}
BOOL SetSecurityDescriptorControl(SECURITY_DESCRIPTOR*d,uint16_t a,uint16_t b){assert(d&&a==4096&&b==a);return TRUE;}
BOOL IsValidSecurityDescriptor(SECURITY_DESCRIPTOR*d){return !!d;}
DWORD GetSecurityInfo(HANDLE h,int k,DWORD n,PSID*o,PSID*g,PACL*acl,PACL*s,PSECURITY_DESCRIPTOR*p){
    assert(k==6&&n==5&&!g&&!s);*o=sid[0];*acl=&((Slot*)h)->permissions.acl;*p=h;return 0;
}
BOOL GetSecurityDescriptorControl(PSECURITY_DESCRIPTOR d,SECURITY_DESCRIPTOR_CONTROL*c,DWORD*r){
    assert(d);*c=mode==24&&signals?0:4096;*r=1;return TRUE;
}
BOOL IsValidAcl(PACL a){return !!a;}
BOOL GetAce(PACL a,DWORD i,void**p){*p=(BYTE*)a+8+36*i;return TRUE;}
static HANDLE create(SECURITY_ATTRIBUTES*a,const wchar_t *name){
    assert(name&&!a->bInheritHandle&&issued<12);
    Slot *s=&slots[issued++];
    memcpy(s->permissions.data,last,8+36*last->AceCount);
    if((mode==2&&issued==1)||(mode==14&&issued==11))err=ERROR_ALREADY_EXISTS;
    return s;
}
HANDLE CreateFileMappingW(HANDLE h,SECURITY_ATTRIBUTES*a,DWORD flags,DWORD up,DWORD n,const wchar_t*name){
    assert(h==INVALID_HANDLE_VALUE&&flags==4&&!up&&n<=1024);return create(a,name);
}
HANDLE CreateEventW(SECURITY_ATTRIBUTES*a,BOOL manual,BOOL init,const wchar_t*n){
    assert(manual&&!init);return create(a,n);
}
void *MapViewOfFile(HANDLE h,DWORD access,DWORD a,DWORD b,size_t n){
    assert((access==2||access==4)&&!a&&!b&&n<=1024);return ((Slot*)h)->store.view;
}
BOOL UnmapViewOfFile(const void*p){return !!p;}
void MemoryBarrier(void){}
BOOL CloseHandle(HANDLE h){
    if(h==&selftoken)return TRUE;
    if(h==&fresh_token[0]||h==&fresh_token[1]){++assoc_close;return TRUE;}
    Slot*s=h;assert(!s->closed);s->closed=1;++closed;return TRUE;
}
BOOL SetEvent(HANDLE h){
    Slot *s=h;
    assert(!s->set&&started);
    if(h==run.go){
        assert(signals==2&&checks==2&&issued==12);
        assert(assoc_open==4&&assoc_compare==4&&assoc_close==4);
        ++signals;
        if(mode==16)return FALSE;
    }else{assert(h==run.obj[signals][PUBLISHED]);++signals;}
    s->set=TRUE;return TRUE;
}
DWORD WaitForSingleObject(HANDLE h,DWORD ms){
    assert(ms==0);
    if(h==&worker[0]||h==&worker[1])return mode==19 && signals?0:WAIT_TIMEOUT;
    return ((Slot*)h)->set?0:WAIT_TIMEOUT;
}
DWORD WaitForMultipleObjects(DWORD n,const HANDLE *events,BOOL all,DWORD ms){
    assert(signals==2&&n==2&&all&&ms>0&&ms<=45000);
    for(unsigned i=0;i<2;i++){
        Seed *s=(Seed*)((Slot*)run.obj[i][SEED])->store.view;
        Offer *o=(Offer*)((Slot*)run.obj[i][OFFER])->store.view;
        assert(s->role==i+1&&events[i]==run.obj[i][OFFERED]&&!memcmp(s->tag,"NC05INR2",8));
        if(mode==6&&i==1)return WAIT_TIMEOUT;
        memcpy(o->challenge,s->challenge,32);memcpy(o->attempt,s->attempt,32);
        memcpy(o->generation,s->generation,32);memcpy(o->release,s->release,32);
        memcpy(o->host_epoch,s->host_epoch,32);
        o->role=s->role;o->self_query=(HANDLE)(uintptr_t)4;
        assert(snap(&worker[i],&q[i],&o->identity)||mode==12);
        if(mode==7)++o->generation[0];
        if(mode==8)o->role=1;
        if(mode==9)++o->identity.process_birth.dwLowDateTime;
        if(mode==10)++o->identity.modified_id.LowPart;
        if(mode==21)++o->challenge[0];
        if(mode==22)++o->identity.sid[24];
        ((Slot*)events[i])->set=TRUE;
    }
    tick+=mode==11?45000:7000;
    return 0;
}
BOOL df_dual_roster_current_r2(ULONGLONG end,struct df_dual_roster_r2*r){
    assert(end==45010);
    if(mode==1)return FALSE;
    r->expires=mode==20?10:60010;r->session=1;
    r->attempt[0]=1;r->release[0]=2;r->generation[0]=3;r->host_epoch[0]=4;
    for(int i=0;i<2;i++){memcpy(r->sid[i],sid[i+1],28);r->sid_size[i]=28;r->challenge[i][0]=5+i;}
    return TRUE;
}
BOOL df_dual_owned_pair_r2(const struct df_dual_roster_r2*r,ULONGLONG t,struct df_dual_owned_r2 pair[2]){
    assert(r&&t&&started&&issued==9);
    if(mode==3)return FALSE;
    for(int i=0;i<2;i++){
        pair[i].process=&worker[i];pair[i].supervisor_ref=(HANDLE)(uintptr_t)8;
        pair[i].pid=20+i;pair[i].birth.dwLowDateTime=120+i;
    }
    return TRUE;
}
BOOL df_dual_bind_held_pair_r2(const struct df_dual_roster_r2*r,const struct df_dual_owned_r2 p[2],
    const Offer o[2],ULONGLONG t,struct df_dual_loans_r2 l[2]){
    assert(r&&p&&o&&t&&signals==2);
    for(int i=0;i<2;i++){
        l[i].primary_query=&q[i];l[i].peer_process=(HANDLE)(uintptr_t)12;
        l[i].peer_query=(HANDLE)(uintptr_t)16;
    }
    return mode!=13;
}
BOOL df_dual_custody_current_r2(const struct df_dual_roster_r2*r,const struct df_dual_owned_r2 p[2],
    const Offer o[2],const struct df_dual_loans_r2 l[2],ULONGLONG t){
    assert(r&&p&&o&&l&&signals==2&&t>tick);
    ++checks;
    if(mode==27)return FALSE;
    if(checks==2){
        assert(t==tick+2000);
        if(mode==15)return FALSE;
        if(mode==17)tick+=2000;
        if(mode==18)++((Offer*)((Slot*)run.obj[0][OFFER])->store.view)->challenge[0];
    }
    return TRUE;
}
BOOL df_dual_exits_preserved_r2(const struct df_dual_roster_r2*r){assert(r);return mode!=23;}
int main(int argc,char**argv){
    assert(argc==2);mode=atoi(argv[1]);
    assert(df_dual_pair_once_r2()==DF_DUAL_HOLD);
    int pre=mode!=1&&mode!=2&&mode!=20;
    assert(df_dual_prepare_r2()==(pre?DF_DUAL_PREPARED:DF_DUAL_HOLD));
    assert(df_dual_prepare_r2()==DF_DUAL_HOLD);
    if(!pre){assert(!signals&&closed==issued);return 0;}
    assert(issued==9);started=1;
    int go=mode==0||mode==16||mode==23;
    assert(df_dual_pair_once_r2()==(mode==16?DF_DUAL_GO_UNKNOWN:go?DF_DUAL_GO_SIGNALED:DF_DUAL_HOLD));
    assert((signals==3)==go);
    if(mode==25)assert(checks==1&&issued==9&&assoc_open==2&&assoc_compare==1&&assoc_close==1);
    if(mode==26)assert(checks==2&&issued==12&&assoc_open==4&&assoc_compare==4&&assoc_close==4);
    if(mode==27)assert(checks==1&&issued==9&&assoc_open==0&&assoc_compare==0&&assoc_close==0);
    assert(df_dual_pair_once_r2()==DF_DUAL_HOLD);
    assert(df_dual_retire_once_r2()==(mode!=23));
    assert(mode==23?closed==0:closed==issued);
    assert(!df_dual_retire_once_r2());
    return 0;
}
