/* DF6-W07-Q04 / F1b-J1, source-only defensive empty-job boundary.
 * Parent H1 d7879ed2a970d0364a3e644eb14438bc32f6815d. NOT a launcher.
 * Windows 10+ SDK, _WIN32_WINNT >= 0x0A00. Advapi32, Bcrypt, Kernelbase.
 * No main, command line, children, assignment, persistence, or remote handles.
 * No success status authorizes dispatch. All outcomes HOLD.
 *
 * Contract: trusted native caller owns private, initialized, unshared storage;
 * pass only pinned distinct ordinary USER SIDs from independent enrollment,
 * never user input. No impersonation, concurrent CloseHandle or mutable inputs.
 * Untrusted evidence must never be cast to these in-process structs.
 * Local namespace: same Windows session only; otherwise stop. Owner retains
 * the original Job while authenticated, task/boot/attempt-bound transport
 * delivers only a 16-byte nonce plus an independently acquired query anchor
 * to the observer. No serialized handle, PID, name alone or outer Job.
 * The anchor must be independently known QUERY-only in observer's own table.
 * This header DOES NOT supply transport, enrollment, or access-mask proof.
 * If absent, DO NOT call; native observation stays blocked. No retries.
 * Observer releases its anchor after Observe, seals the outcome, then acks.
 * Custodian closes its private original only AFTER the authenticated ack,
 * or quarantines the failed attempt for bounded cleanup. No time authority
 * or proof of last reference here. H1 5/15s gates remain external.
 * The fresh creator holds ALL_ACCESS; the owner can alter the DACL.
 * Only the observer's explicit query ACE is installed. This is NOT protection
 * against a dishonest custodian/admin or proof of effective identity isolation.
 * A non-elevated token alone does not prove that enrollment. No H1 seal.
 * Source references (Microsoft Learn /en-us/windows/win32/api/):
 * jobapi2/nf-jobapi2-createjobobjectw, jobapi2/nf-jobapi2-openjobobjectw,
 * jobapi2/nf-jobapi2-queryinformationjobobject,
 * handleapi/nf-handleapi-compareobjecthandles, bcrypt/nf-bcrypt-bcryptgenrandom.
 */
#ifndef DF6_Q04_F1B_J1_H
#define DF6_Q04_F1B_J1_H
#include <windows.h>
#include <bcrypt.h>
#include <string.h>
#if !defined(_WIN32_WINNT) || _WIN32_WINNT < 0x0A00
#error J1 requires Windows 10+; no fallback to numeric handle equality
#endif
typedef struct { BYTE b[16]; } J1Nonce;
typedef struct { HANDLE privateOwner; J1Nonce nonce; } J1Lease;
typedef struct { DWORD total, active, terminated, flags, bound; } J1Cut;
typedef enum {
    J1_FAILED_HOLD=0, J1_COLLISION_HOLD, J1_RELEASE_UNKNOWN_HOLD,
    J1_CREATED_HOLD, J1_EMPTY_CUT_HOLD, J1_RELEASED_HOLD
} J1Status;

static BOOL j1_actor(PSID expected, PSID other) {
    HANDLE t = NULL;
    DWORD n = 0;
    TOKEN_ELEVATION e = {0};
    union { TOKEN_USER align; BYTE bytes[sizeof(TOKEN_USER)+SECURITY_MAX_SID_SIZE]; } u;
    BOOL ok;
    if (!expected || !other || !IsValidSid(expected) || !IsValidSid(other)
        || EqualSid(expected,other)) return FALSE;
    if (OpenThreadToken(GetCurrentThread(),TOKEN_QUERY,TRUE,&t)) {
        CloseHandle(t); return FALSE;
    }
    if (GetLastError()!=ERROR_NO_TOKEN ||
        !OpenProcessToken(GetCurrentProcess(),TOKEN_QUERY,&t)) return FALSE;
    ok = GetTokenInformation(t,TokenElevation,&e,sizeof e,&n) &&
         !e.TokenIsElevated &&
         GetTokenInformation(t,TokenUser,u.bytes,sizeof u.bytes,&n) &&
         EqualSid(((TOKEN_USER*)u.bytes)->User.Sid,expected);
    return CloseHandle(t) && ok;
}

static BOOL j1_name(const J1Nonce *nonce,WCHAR out[64]) {
    static const WCHAR p[] = L"Local\\DF6_W07_Q04_F1b_J1_";
    static const WCHAR hex[] = L"0123456789abcdef";
    DWORD i,k=ARRAYSIZE(p)-1,seen=0;
    if (!nonce || k+32>=64) return FALSE;
    memcpy(out,p,sizeof p);
    for (i=0;i<16;i++) {
        BYTE b=nonce->b[i]; seen |= b;
        out[k++]=hex[b>>4]; out[k++]=hex[b&15];
    }
    out[k]=0; return seen!=0;
}

static BOOL j1_empty(HANDLE job,J1Cut *cut) {
    JOBOBJECT_BASIC_ACCOUNTING_INFORMATION a = {0};
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION l = {0};
    DWORD f=0,n=0;
    if (!job || job==INVALID_HANDLE_VALUE || !GetHandleInformation(job,&f) ||
        f!=0 || !QueryInformationJobObject(job,JobObjectExtendedLimitInformation,
          &l,sizeof l,&n) || n!=sizeof l ||
        !QueryInformationJobObject(job,JobObjectBasicAccountingInformation,
          &a,sizeof a,&n) || n!=sizeof a) return FALSE;
    cut->total=a.TotalProcesses; cut->active=a.ActiveProcesses;
    cut->terminated=a.TotalTerminatedProcesses;
    cut->flags=l.BasicLimitInformation.LimitFlags;
    cut->bound=l.BasicLimitInformation.ActiveProcessLimit;
    return !cut->total && !cut->active && !cut->terminated &&
      cut->bound==3 && cut->flags==
      (JOB_OBJECT_LIMIT_ACTIVE_PROCESS|JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE);
}

/* Trusted custodian only. Original handle never leaves this role. */
static J1Status J1Begin(PSID cust,PSID obs,J1Lease *lease) {
    J1Nonce nonce = {0}; WCHAR name[64];
    SECURITY_DESCRIPTOR sd;
    SECURITY_ATTRIBUTES sa = {sizeof sa,&sd,FALSE};
    union { DWORD align; BYTE bytes[sizeof(ACL)+sizeof(ACCESS_ALLOWED_ACE)+SECURITY_MAX_SID_SIZE]; } buf;
    PACL acl=(PACL)buf.bytes;
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION l = {0};
    J1Cut cut; HANDLE h; DWORD err;
    if (!lease || lease->privateOwner || !j1_actor(cust,obs) ||
        BCryptGenRandom(NULL,nonce.b,sizeof nonce.b,BCRYPT_USE_SYSTEM_PREFERRED_RNG)!=0 ||
        !j1_name(&nonce,name) ||
        !InitializeAcl(acl,sizeof buf.bytes,ACL_REVISION) ||
        !AddAccessAllowedAce(acl,ACL_REVISION,JOB_OBJECT_QUERY,obs) ||
        !InitializeSecurityDescriptor(&sd,SECURITY_DESCRIPTOR_REVISION) ||
        !SetSecurityDescriptorOwner(&sd,cust,FALSE) ||
        !SetSecurityDescriptorDacl(&sd,TRUE,acl,FALSE) ||
        !SetSecurityDescriptorControl(&sd,SE_DACL_PROTECTED,SE_DACL_PROTECTED))
        return J1_FAILED_HOLD;
    SetLastError(ERROR_SUCCESS);
    h=CreateJobObjectW(&sa,name);
    err=GetLastError();
    if (!h) return J1_FAILED_HOLD;
    if (err!=ERROR_SUCCESS) {
        if (!CloseHandle(h)) return J1_RELEASE_UNKNOWN_HOLD;
        return err==ERROR_ALREADY_EXISTS ? J1_COLLISION_HOLD : J1_FAILED_HOLD;
    }
    l.BasicLimitInformation.LimitFlags=JOB_OBJECT_LIMIT_ACTIVE_PROCESS|
                                      JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    l.BasicLimitInformation.ActiveProcessLimit=3;
    if (!SetInformationJobObject(h,JobObjectExtendedLimitInformation,&l,sizeof l)
        || !j1_empty(h,&cut))
        return CloseHandle(h)?J1_FAILED_HOLD:J1_RELEASE_UNKNOWN_HOLD;
    lease->privateOwner=h; lease->nonce=nonce;
    return J1_CREATED_HOLD;
}

/* No raw name or process control. Anchor is borrowed, not consumed.
 * Only J1_EMPTY_CUT_HOLD carries a usable local empty snapshot.
 * Clear error cases; never promote a stale cut. */
static J1Status J1Observe(PSID obs,PSID cust,const J1Nonce *nonce,
                          HANDLE independentQueryAnchor,J1Cut *out) {
    WCHAR name[64]; HANDLE h; BOOL ok; DWORD f=0; J1Cut cut={0};
    if (!out) return J1_FAILED_HOLD;
    ZeroMemory(out,sizeof *out);
    if (!j1_actor(obs,cust) || !j1_name(nonce,name) ||
        !independentQueryAnchor || independentQueryAnchor==INVALID_HANDLE_VALUE ||
        !GetHandleInformation(independentQueryAnchor,&f) || f!=0)
        return J1_FAILED_HOLD;
    h=OpenJobObjectW(JOB_OBJECT_QUERY,FALSE,name);
    if (!h) return J1_FAILED_HOLD;
    ok=h!=independentQueryAnchor &&
       CompareObjectHandles(h,independentQueryAnchor) && j1_empty(h,&cut);
    if (!CloseHandle(h)) return J1_RELEASE_UNKNOWN_HOLD;
    if (!ok) return J1_FAILED_HOLD;
    *out=cut; return J1_EMPTY_CUT_HOLD;
}

/* Local close only. Does not certify cleanup outside this process. */
static J1Status J1Release(J1Lease *lease) {
    HANDLE h;
    if (!lease || !lease->privateOwner) return J1_FAILED_HOLD;
    h=lease->privateOwner; ZeroMemory(lease,sizeof *lease);
    if (!CloseHandle(h)) return J1_RELEASE_UNKNOWN_HOLD;
    return J1_RELEASED_HOLD;
}
#endif
