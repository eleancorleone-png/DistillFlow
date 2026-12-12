/* W07 Q04 A1: pinned primary-token readback only. Source, not authority.
 * The private build must bind the independently pre-enrolled local
 * <machine>\DFW07A1Witness SID, never the SID observed during the attempt.
 * No fallback to account translation, arguments, environment or discovery.
 * Do not publish the private pins, header, object files, logs or images.
 * Shared code is not independently verified identity or custody. */
#ifndef W07_A1_TOKEN_H
#define W07_A1_TOKEN_H

#include <stdint.h>
#include <stddef.h>

#if !defined(W07_A1_PRIVATE_MACHINE) || !defined(W07_A1_PRIVATE_LOGON_SID)
#error A1 requires protected private wide-string pins; not enrolled
#endif

#define A1_LOCAL_NAME L"DFW07A1Witness"
#define SERVICE_NAME L"DFW07WitnessC1a"
#define A1_SERVICE_SID L"S-1-5-80-3258346878-484105850-1210565807-3595492559-4255740827"
static const WCHAR machine_pin[]=W07_A1_PRIVATE_MACHINE;
static const WCHAR user_pin[]=W07_A1_PRIVATE_LOGON_SID;

typedef union { TOKEN_USER user; TOKEN_GROUPS groups; TOKEN_PRIVILEGES privs; BYTE bytes[16384]; } token_buffer;
typedef struct {
    DWORD ordinary_matches, ordinary_mask, restricted_matches, restricted_mask;
} pin_facts;

static BOOL no_thread_token(void) {
    HANDLE t=NULL;
    if (!OpenThreadToken(GetCurrentThread(),TOKEN_QUERY,TRUE,&t))
        return GetLastError()==ERROR_NO_TOKEN;
    CloseHandle(t);
    return FALSE;
}

/* Reject aliases, builtins, reserved local RIDs and non-account shapes.
   Shape cannot distinguish domain vs SAM. The exact prebound machine/SID
   pair and a separate trusted local SAM attestation remain mandatory. */
static BOOL expected_user(PSID sid) {
    WCHAR machine[MAX_COMPUTERNAME_LENGTH+1]={0};
    DWORD chars=ARRAYSIZE(machine);
    LPWSTR canonical=NULL;
    BOOL ok;
    if (!GetComputerNameW(machine,&chars) || !chars ||
        chars!=ARRAYSIZE(machine_pin)-1 || _wcsicmp(machine,machine_pin) ||
        !IsValidSid(sid) || *GetSidSubAuthorityCount(sid)!=5 ||
        *GetSidSubAuthority(sid,0)!=21 || *GetSidSubAuthority(sid,4)<1000 ||
        !*GetSidSubAuthority(sid,1) || !*GetSidSubAuthority(sid,2) ||
        !*GetSidSubAuthority(sid,3) || wcsncmp(user_pin,L"S-1-5-21-",9) ||
        !ConvertSidToStringSidW(sid,&canonical)) return FALSE;
    ok=wcslen(canonical)==ARRAYSIZE(user_pin)-1 && !wcscmp(canonical,user_pin);
    if (LocalFree(canonical)) ok=FALSE;
    return ok;
}

static BOOL bounded_sid(const token_buffer *data, DWORD size, PSID sid) {
    uintptr_t start=(uintptr_t)data->bytes, ptr=(uintptr_t)sid;
    size_t offset, need;
    const BYTE *bytes=(const BYTE*)sid;
    if (!sid || size>sizeof(data->bytes) || ptr<start) return FALSE;
    offset=(size_t)(ptr-start);
    if (offset>size || size-offset<8) return FALSE;
    need=8u+4u*(size_t)bytes[1];
    return need<=size-offset && IsValidSid(sid);
}

static BOOL primary_stats(HANDLE token, TOKEN_STATISTICS *stats) {
    DWORD n=0;
    return GetTokenInformation(token,TokenStatistics,stats,(DWORD)sizeof(*stats),&n)
        && n==sizeof(*stats) && stats->TokenType==TokenPrimary;
}

static BOOL collect_token(HANDLE process, PSID logon, PSID pin, pin_facts *facts) {
    TOKEN_STATISTICS start={0}, finish={0};
    HANDLE token=NULL;
    token_buffer t;
    TOKEN_ELEVATION elevation;
    DWORD got=0, i;
    LUID traverse;
    BOOL enabled=FALSE, match=FALSE, close_ok;
    if (!OpenProcessToken(process,TOKEN_QUERY,&token)) return FALSE;
    if (!primary_stats(token,&start)) goto done;
    if (!GetTokenInformation(token,TokenElevation,&elevation,(DWORD)sizeof(elevation),&got) ||
        got!=sizeof(elevation) || elevation.TokenIsElevated) goto done;
    if (!GetTokenInformation(token,TokenUser,&t,(DWORD)sizeof(t),&got) ||
        got<sizeof(TOKEN_USER) || !bounded_sid(&t,got,t.user.User.Sid) ||
        !EqualSid(t.user.User.Sid,logon)) goto done;
    if (!LookupPrivilegeValueW(NULL,L"SeChangeNotifyPrivilege",&traverse) ||
        !GetTokenInformation(token,TokenPrivileges,&t,(DWORD)sizeof(t),&got) ||
        got<sizeof(TOKEN_PRIVILEGES) || got>sizeof(t) ||
        t.privs.PrivilegeCount!=1 ||
        t.privs.Privileges[0].Luid.LowPart!=traverse.LowPart ||
        t.privs.Privileges[0].Luid.HighPart!=traverse.HighPart ||
        !(t.privs.Privileges[0].Attributes&SE_PRIVILEGE_ENABLED) ||
        (t.privs.Privileges[0].Attributes&SE_PRIVILEGE_REMOVED)) goto done;
    if (!GetTokenInformation(token,TokenGroups,&t,(DWORD)sizeof(t),&got) ||
        got>sizeof(t) || got<(DWORD)offsetof(TOKEN_GROUPS,Groups) ||
        t.groups.GroupCount>(got-(DWORD)offsetof(TOKEN_GROUPS,Groups))/sizeof(SID_AND_ATTRIBUTES)) goto done;
    for (i=0;i<t.groups.GroupCount;++i) {
        SID_AND_ATTRIBUTES *r=&t.groups.Groups[i];
        if (!bounded_sid(&t,got,r->Sid) || IsWellKnownSid(r->Sid,WinBuiltinAdministratorsSid)) goto done;
        if (EqualSid(r->Sid,pin)) {
            ++facts->ordinary_matches;
            facts->ordinary_mask=r->Attributes;
        }
        if (EqualSid(r->Sid,pin) && (r->Attributes&SE_GROUP_ENABLED) &&
            !(r->Attributes&SE_GROUP_USE_FOR_DENY_ONLY)) enabled=TRUE;
    }
    if (!GetTokenInformation(token,TokenRestrictedSids,&t,(DWORD)sizeof(t),&got) ||
        got>sizeof(t) || got<(DWORD)offsetof(TOKEN_GROUPS,Groups) ||
        t.groups.GroupCount>(got-(DWORD)offsetof(TOKEN_GROUPS,Groups))/sizeof(SID_AND_ATTRIBUTES)) goto done;
    for (i=0;i<t.groups.GroupCount;++i) {
        PSID sid=t.groups.Groups[i].Sid;
        if (!bounded_sid(&t,got,sid)) goto done;
        if (EqualSid(sid,pin)) {
            ++facts->restricted_matches;
            facts->restricted_mask=t.groups.Groups[i].Attributes;
        }
    }
    if (!primary_stats(token,&finish) ||
        start.TokenId.LowPart!=finish.TokenId.LowPart ||
        start.TokenId.HighPart!=finish.TokenId.HighPart ||
        start.ModifiedId.LowPart!=finish.ModifiedId.LowPart ||
        start.ModifiedId.HighPart!=finish.ModifiedId.HighPart) goto done;
    match=enabled && facts->ordinary_matches==1 && facts->restricted_matches==1;
done:
    close_ok=CloseHandle(token);
    return match && close_ok;
}

static BOOL a1_readback(HANDLE process, pin_facts *out) {
    PSID logon=NULL, pin=NULL;
    pin_facts facts={0};
    BOOL ok=FALSE;
    if (!no_thread_token() || !ConvertStringSidToSidW(user_pin,&logon)) return FALSE;
    if (expected_user(logon) && ConvertStringSidToSidW(A1_SERVICE_SID,&pin) &&
        !EqualSid(logon,pin) && collect_token(process,logon,pin,&facts) &&
        no_thread_token()) ok=TRUE;
    if (pin && LocalFree(pin)) ok=FALSE;
    if (LocalFree(logon)) ok=FALSE;
    if (ok) *out=facts;
    return ok;
}
#endif
