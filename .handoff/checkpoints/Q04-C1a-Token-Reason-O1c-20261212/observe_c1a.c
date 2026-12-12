/* Q04 C1a-O1c: fixed service read-only diagnostic. Source only.
 * No starts, installs, stops, control calls, storage actions, or network.
 * 79 is always HOLD. Image path is not file hash/custody proof. Caller
 * must independently pin the published file and identify the observer.
 * QueryServiceStatusEx is only a current report; keep the actual process
 * handle open across the second SCM sample and exit readback. No PID
 * handles are exported. Do not archive raw PID/birth outside the test host.
 */
#define WIN32_LEAN_AND_MEAN
#define _WIN32_WINNT 0x0A00
#include <windows.h>
#include <winsvc.h>
#include <sddl.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <wchar.h>

#define SERVICE_NAME L"DFW07WitnessC1a"
#define VIRTUAL_SID L"S-1-5-80-3258346878-484105850-1210565807-3595492559-4255740827"
#define EXPECTED_IMAGE L"C:\\ProgramData\\DistillFlow-W07-Q04-Lab-R1\\Publish-Witness-C1a-01\\witness_c1a.exe"
typedef union { TOKEN_USER user; TOKEN_GROUPS groups; BYTE bytes[16384]; } token_buffer;

static BOOL status_sample(SC_HANDLE service, SERVICE_STATUS_PROCESS *out) {
    DWORD needed=0;
    return QueryServiceStatusEx(service,SC_STATUS_PROCESS_INFO,(BYTE*)out,
        (DWORD)sizeof(*out),&needed) &&
        out->dwServiceType==SERVICE_WIN32_OWN_PROCESS;
}
static BOOL live(SC_HANDLE service, SERVICE_STATUS_PROCESS *out) {
    return status_sample(service,out) &&
        out->dwCurrentState==SERVICE_RUNNING && out->dwProcessId!=0;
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

/* O1c diagnostic: distinguish absent from disabled or deny-only. Never
 * substitute account, restriction, default bit or membership APIs for the
 * exact ordinary enabled-group test. Only retain the fixed pin's masks.
 * TokenStatistics brackets provide change detection, not lifetime proof.
 * Existing controller parsers must explicitly approve this schema delta. */
typedef struct {
    DWORD ordinary_matches, ordinary_mask, restricted_matches, restricted_mask;
} pin_facts;

static BOOL primary_stats(HANDLE token, TOKEN_STATISTICS *stats) {
    DWORD n=0;
    return GetTokenInformation(token,TokenStatistics,stats,(DWORD)sizeof(*stats),&n)
        && n==sizeof(*stats) && stats->TokenType==TokenPrimary;
}

static const char *ordinary_reason(const pin_facts *facts) {
    DWORD a=facts->ordinary_mask;
    if (!facts->ordinary_matches) return "absent";
    if (facts->ordinary_matches!=1) return "duplicate";
    if (a&SE_GROUP_USE_FOR_DENY_ONLY)
        return (a&SE_GROUP_ENABLED) ? "inconsistent" : "deny_only";
    if (a&SE_GROUP_ENABLED) return "enabled_non_deny";
    return (a&SE_GROUP_ENABLED_BY_DEFAULT) ? "default_not_enabled" : "disabled";
}

static BOOL collect_token(HANDLE process, PSID pin, BOOL *found_enabled_group, pin_facts *facts) {
    TOKEN_STATISTICS start={0}, finish={0};
    HANDLE token=NULL;
    token_buffer t;
    TOKEN_ELEVATION elevation;
    DWORD got=0, i;
    BOOL restricted=FALSE, match=FALSE, close_ok;
    *found_enabled_group=FALSE;
    if (!OpenProcessToken(process,TOKEN_QUERY,&token)) return FALSE;
    if (!primary_stats(token,&start)) goto done;
    if (!GetTokenInformation(token,TokenElevation,&elevation,(DWORD)sizeof(elevation),&got) ||
        got!=sizeof(elevation) || elevation.TokenIsElevated) goto done;
    if (!GetTokenInformation(token,TokenUser,&t,(DWORD)sizeof(t),&got) ||
        got<sizeof(TOKEN_USER) || !bounded_sid(&t,got,t.user.User.Sid) ||
        !EqualSid(t.user.User.Sid,pin)) goto done;
    if (!GetTokenInformation(token,TokenGroups,&t,(DWORD)sizeof(t),&got) ||
        got<(DWORD)offsetof(TOKEN_GROUPS,Groups) ||
        t.groups.GroupCount>(got-(DWORD)offsetof(TOKEN_GROUPS,Groups))/sizeof(SID_AND_ATTRIBUTES)) goto done;
    for (i=0;i<t.groups.GroupCount;++i) {
        SID_AND_ATTRIBUTES *r=&t.groups.Groups[i];
        if (!bounded_sid(&t,got,r->Sid) || IsWellKnownSid(r->Sid,WinBuiltinAdministratorsSid)) goto done;
        if (EqualSid(r->Sid,pin)) {
            ++facts->ordinary_matches;
            facts->ordinary_mask=r->Attributes;
        }
        if (EqualSid(r->Sid,pin) && (r->Attributes&SE_GROUP_ENABLED) &&
            !(r->Attributes&SE_GROUP_USE_FOR_DENY_ONLY)) *found_enabled_group=TRUE;
    }
    if (!GetTokenInformation(token,TokenRestrictedSids,&t,(DWORD)sizeof(t),&got) ||
        got<(DWORD)offsetof(TOKEN_GROUPS,Groups) ||
        t.groups.GroupCount>(got-(DWORD)offsetof(TOKEN_GROUPS,Groups))/sizeof(SID_AND_ATTRIBUTES)) goto done;
    for (i=0;i<t.groups.GroupCount;++i) {
        PSID sid=t.groups.Groups[i].Sid;
        if (!bounded_sid(&t,got,sid)) goto done;
        if (EqualSid(sid,pin)) {
            restricted=TRUE;
            ++facts->restricted_matches;
            facts->restricted_mask=t.groups.Groups[i].Attributes;
        }
    }
    if (!primary_stats(token,&finish) ||
        start.TokenId.LowPart!=finish.TokenId.LowPart ||
        start.TokenId.HighPart!=finish.TokenId.HighPart ||
        start.ModifiedId.LowPart!=finish.ModifiedId.LowPart ||
        start.ModifiedId.HighPart!=finish.ModifiedId.HighPart) goto done;
    if (facts->ordinary_matches!=1 || facts->restricted_matches!=1)
        *found_enabled_group=FALSE;
    match=restricted;
done:
    close_ok=CloseHandle(token);
    return match && close_ok;
}

int wmain(int argc, wchar_t **argv) {
    SC_HANDLE scm=NULL, service=NULL;
    HANDLE process=NULL;
    PSID pin=NULL;
    SERVICE_STATUS_PROCESS before={0}, after={0};
    FILETIME birth={0}, birth2={0}, death, kernel, user;
    SERVICE_STATUS_PROCESS terminal={0};
    wchar_t image[MAX_PATH];
    DWORD chars=ARRAYSIZE(image), exit_code=0, observed_pid=0;
    pin_facts facts={0};
    BOOL observed=FALSE;
    BOOL group=FALSE, artifacts=FALSE, terminal_seen=FALSE, clean=TRUE;
    const char *reason="args";
    (void)argv;
    if (argc!=1) goto end;
    reason="scm";
    if (!(scm=OpenSCManagerW(NULL,NULL,SC_MANAGER_CONNECT))) goto end;
    if (!(service=OpenServiceW(scm,SERVICE_NAME,SERVICE_QUERY_STATUS))) goto end;
    reason="status";
    if (!live(service,&before)) goto end;
    reason="process";
    process=OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION|SYNCHRONIZE,FALSE,before.dwProcessId);
    if (!process || GetProcessId(process)!=before.dwProcessId ||
        WaitForSingleObject(process,0)!=WAIT_TIMEOUT ||
        !GetProcessTimes(process,&birth,&death,&kernel,&user) ||
        (birth.dwLowDateTime==0 && birth.dwHighDateTime==0) ||
        !QueryFullProcessImageNameW(process,0,image,&chars) ||
        _wcsicmp(image,EXPECTED_IMAGE)) goto end;
    reason="token";
    if (!ConvertStringSidToSidW(VIRTUAL_SID,&pin) ||
        !collect_token(process,pin,&group,&facts)) goto end;
    reason="status_changed";
    if (!live(service,&after) || after.dwProcessId!=before.dwProcessId ||
        !GetProcessTimes(process,&birth2,&death,&kernel,&user) ||
        CompareFileTime(&birth,&birth2)!=0 ||
        WaitForSingleObject(process,0)!=WAIT_TIMEOUT) goto end;
    artifacts=TRUE;
    observed_pid=before.dwProcessId;
    /* This is a diagnostic readiness marker, not authorization.  Keep the
       validated handle open.  A caller can request normal service stop only
       within its separately granted test scope and deadline. */
    reason="readiness_io";
    if (printf("{\"event\":\"observed_ready\",\"local_pid\":%lu,"
               "\"local_birth\":\"%08lX%08lX\",\"gate\":79}\n",
               observed_pid,birth.dwHighDateTime,birth.dwLowDateTime)<0 ||
        fflush(stdout)!=0) goto end;
    reason="terminal_unknown";
    if (WaitForSingleObject(process,12000)!=WAIT_OBJECT_0 ||
        !GetExitCodeProcess(process,&exit_code) || exit_code!=79 ||
        !status_sample(service,&terminal) || terminal.dwCurrentState!=SERVICE_STOPPED ||
        terminal.dwProcessId!=0 || terminal.dwWin32ExitCode!=NO_ERROR ||
        terminal.dwServiceSpecificExitCode!=0) goto end;
    terminal_seen=TRUE;
    reason="bounded_readback_only";
end:
    if (pin && LocalFree(pin)!=NULL) clean=FALSE;
    if (process && !CloseHandle(process)) clean=FALSE;
    if (service && !CloseServiceHandle(service)) clean=FALSE;
    if (scm && !CloseServiceHandle(scm)) clean=FALSE;
    observed=artifacts&&clean&&terminal_seen;
    /* If unknown, all four numeric diagnostics are placeholders, never
       evidence of absence. Masks count only for a single target match. */
    printf("{\"gate\":79,\"reason\":\"%s\",\"bounded_readback\":%s,"
           "\"service_sid_in_enabled_groups\":%s,\"held_exit_stop_pair\":%s,"
           "\"local_pid\":%lu,\"local_birth\":\"%08lX%08lX\","
           "\"pin_diagnostic\":\"O1c\",\"ordinary_reason\":\"%s\","
           "\"ordinary_matches\":%lu,\"ordinary_mask_if_unique\":%lu,"
           "\"restricted_matches\":%lu,\"restricted_mask_if_unique\":%lu,"
           "\"cleanup_proven\":false,\"formal_acceptance\":false}\n",
           clean?reason:"cleanup",artifacts&&clean?"true":"false",
           observed&&group?"true":"false",
           terminal_seen&&clean?"true":"false",
           artifacts&&clean?observed_pid:0ul,
           artifacts&&clean?birth.dwHighDateTime:0ul,
           artifacts&&clean?birth.dwLowDateTime:0ul,
           observed?ordinary_reason(&facts):"unknown",
           observed?facts.ordinary_matches:0ul,
           observed&&facts.ordinary_matches==1?facts.ordinary_mask:0ul,
           observed?facts.restricted_matches:0ul,
           observed&&facts.restricted_matches==1?facts.restricted_mask:0ul);
    return 79;
}
