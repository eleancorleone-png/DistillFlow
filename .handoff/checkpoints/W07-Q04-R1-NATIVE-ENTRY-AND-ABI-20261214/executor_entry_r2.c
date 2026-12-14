/*
 * NC05 native fixed-entry front end, personal use. No candidate deployment.
 * Reuse A1's bounded token-buffer check and F1's fixed diagnostic posture;
 * F1's sibling creation is intentionally not reused.
 * Compile as C11. Required binder/provider symbols are unresolved here.
 * If exact qualified providers are absent, linkage fails: no executable.
 * This translation unit opens only current token query handles and exposes
 * no registration, process creation, environment, network or filesystem API.
 */
#include "nc05_native_fixed_port_r1.h"
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <sodium.h>

enum { HOLD_INVOCATION = 73, HOLD_IDENTITY = 74, HOLD_BINDING = 75,
       HOLD_CRYPTO_INITIALIZATION = 76, HOLD_PROVIDER_RETURNED = 79 };

static const BYTE profile_pin[DF_NC05_DIGEST_BYTES] = {
    0xd0,0x10,0x0c,0xed,0xfe,0x80,0x6f,0x81,0xc4,0xb5,0xf3,0xc9,0x83,0xdc,0x99,0x64,
    0x96,0x1f,0x65,0x5e,0x72,0x58,0x38,0x6e,0x39,0x7a,0x6b,0x05,0x2a,0xd1,0xb9,0x78
};
static const BYTE schedule_pin[DF_NC05_DIGEST_BYTES] = {
    0x71,0x94,0xfb,0x95,0x1e,0x4f,0xf7,0x67,0x04,0xb9,0xf0,0x8d,0xa4,0x8e,0x6e,0x38,
    0x98,0x17,0xa7,0x3b,0xfd,0xd6,0x1d,0xba,0x22,0xbd,0x2a,0x5d,0x8e,0x88,0xfc,0x83
};

typedef union {
    TOKEN_USER user;
    TOKEN_GROUPS groups;
    TOKEN_MANDATORY_LABEL level;
    BYTE bytes[16384];
} df_token_blob;

static BOOL no_impersonation(void)
{
    HANDLE token = NULL;
    if (OpenThreadToken(GetCurrentThread(), TOKEN_QUERY, TRUE, &token)) {
        (void)CloseHandle(token);
        return FALSE;
    }
    return GetLastError() == ERROR_NO_TOKEN;
}

static BOOL fixed_token_info(HANDLE token, TOKEN_INFORMATION_CLASS cls, void *out, DWORD size)
{
    DWORD actual = 0;
    return GetTokenInformation(token, cls, out, size, &actual) && actual == size;
}

static BOOL blob_info(HANDLE token, TOKEN_INFORMATION_CLASS cls, df_token_blob *out,
                      DWORD minimum, DWORD *actual)
{
    *actual = 0;
    return GetTokenInformation(token, cls, out, (DWORD)sizeof(*out), actual) &&
           *actual >= minimum && *actual <= (DWORD)sizeof(*out);
}

static BOOL bounded_sid(const df_token_blob *blob, DWORD bytes, PSID sid)
{
    const uintptr_t start = (uintptr_t)blob->bytes, p = (uintptr_t)sid;
    size_t offset, required;
    if (sid == NULL || p < start || (p % sizeof(DWORD)) != 0)
        return FALSE;
    offset = (size_t)(p - start);
    if (offset > (size_t)bytes || (size_t)bytes - offset < 8u)
        return FALSE;
    required = 8u + 4u * (size_t)blob->bytes[offset + 1u];
    return required <= (size_t)bytes - offset && IsValidSid(sid);
}

static BOOL same_luid(LUID a, LUID b)
{
    return a.LowPart == b.LowPart && a.HighPart == b.HighPart;
}

static BOOL identity_equal(const struct df_nc05_native_identity_r1 *a,
                           const struct df_nc05_native_identity_r1 *b)
{
    return a->process_id == b->process_id && a->session_id == b->session_id &&
           a->sid_size > 0 && a->sid_size <= (DWORD)sizeof(a->sid) &&
           a->sid_size == b->sid_size && memcmp(a->sid, b->sid, (size_t)a->sid_size) == 0 &&
           same_luid(a->authentication_id, b->authentication_id) &&
           same_luid(a->token_id, b->token_id) && same_luid(a->modified_id, b->modified_id) &&
           a->process_birth.dwLowDateTime == b->process_birth.dwLowDateTime &&
           a->process_birth.dwHighDateTime == b->process_birth.dwHighDateTime;
}

static BOOL capture_identity(struct df_nc05_native_identity_r1 *out)
{
    const SID_IDENTIFIER_AUTHORITY nt = SECURITY_NT_AUTHORITY;
    const SID_IDENTIFIER_AUTHORITY il = SECURITY_MANDATORY_LABEL_AUTHORITY;
    TOKEN_STATISTICS before, after;
    TOKEN_ELEVATION raised;
    TOKEN_ELEVATION_TYPE elevation_type;
    DWORD app_container, bytes, i;
    FILETIME death, kernel, user;
    df_token_blob blob;
    PSID sid;
    HANDLE token = NULL;
    const HANDLE proc = GetCurrentProcess();
    struct df_nc05_native_identity_r1 facts;
    BOOL ok = FALSE;

    memset(&facts, 0, sizeof(facts));
    if (!no_impersonation() || !OpenProcessToken(proc, TOKEN_QUERY, &token))
        return FALSE;
    if (!fixed_token_info(token, TokenStatistics, &before, (DWORD)sizeof(before)) ||
        before.TokenType != TokenPrimary ||
        !fixed_token_info(token, TokenElevation, &raised, (DWORD)sizeof(raised)) ||
        raised.TokenIsElevated ||
        !fixed_token_info(token, TokenElevationType, &elevation_type, (DWORD)sizeof(elevation_type)) ||
        elevation_type != TokenElevationTypeDefault ||
        !fixed_token_info(token, TokenIsAppContainer, &app_container, (DWORD)sizeof(app_container)) ||
        app_container != 0 ||
        !fixed_token_info(token, TokenSessionId, &facts.session_id, (DWORD)sizeof(facts.session_id)) ||
        facts.session_id == 0 ||
        !blob_info(token, TokenUser, &blob, (DWORD)sizeof(TOKEN_USER), &bytes))
        goto done;

    sid = blob.user.User.Sid;
    if (!bounded_sid(&blob, bytes, sid) ||
        memcmp(GetSidIdentifierAuthority(sid), &nt, sizeof(nt)) != 0 ||
        *GetSidSubAuthorityCount(sid) != 5 || *GetSidSubAuthority(sid, 0) != 21 ||
        *GetSidSubAuthority(sid, 4) < 1000)
        goto done;
    /* Domain versus local SAM is not encoded reliably by the SID shape.
       The protected original registrar must establish local provenance. */
    facts.sid_size = GetLengthSid(sid);
    if (facts.sid_size == 0 || facts.sid_size > (DWORD)sizeof(facts.sid))
        goto done;
    memcpy(facts.sid, sid, (size_t)facts.sid_size);

    if (!blob_info(token, TokenIntegrityLevel, &blob, (DWORD)sizeof(TOKEN_MANDATORY_LABEL), &bytes))
        goto done;
    sid = blob.level.Label.Sid;
    if (!bounded_sid(&blob, bytes, sid) ||
        memcmp(GetSidIdentifierAuthority(sid), &il, sizeof(il)) != 0 ||
        *GetSidSubAuthorityCount(sid) != 1 ||
        *GetSidSubAuthority(sid, 0) != SECURITY_MANDATORY_MEDIUM_RID)
        goto done;
    if (!blob_info(token, TokenGroups, &blob, (DWORD)offsetof(TOKEN_GROUPS, Groups), &bytes) ||
        (size_t)blob.groups.GroupCount >
            ((size_t)bytes - offsetof(TOKEN_GROUPS, Groups)) / sizeof(SID_AND_ATTRIBUTES))
        goto done;
    for (i = 0; i < blob.groups.GroupCount; ++i) {
        sid = blob.groups.Groups[i].Sid;
        if (!bounded_sid(&blob, bytes, sid) || IsWellKnownSid(sid, WinBuiltinAdministratorsSid))
            goto done; /* Reject even a deny-only Administrators SID. */
    }

    facts.process_id = GetProcessId(proc);
    facts.token_id = before.TokenId;
    facts.authentication_id = before.AuthenticationId;
    facts.modified_id = before.ModifiedId;
    ok = facts.process_id != 0 &&
         GetProcessTimes(proc, &facts.process_birth, &death, &kernel, &user) &&
         (facts.process_birth.dwLowDateTime != 0 || facts.process_birth.dwHighDateTime != 0) &&
         fixed_token_info(token, TokenStatistics, &after, (DWORD)sizeof(after)) &&
         after.TokenType == TokenPrimary && same_luid(facts.token_id, after.TokenId) &&
         same_luid(facts.authentication_id, after.AuthenticationId) &&
         same_luid(facts.modified_id, after.ModifiedId);
done:
    if (!CloseHandle(token) || !ok || !no_impersonation())
        return FALSE;
    *out = facts;
    return TRUE;
}

static BOOL nonzero_pin(const BYTE value[DF_NC05_DIGEST_BYTES])
{
    size_t i;
    for (i = 0; i < DF_NC05_DIGEST_BYTES; ++i)
        if (value[i] != 0) return TRUE;
    return FALSE;
}

static BOOL exact_binding(const struct df_nc05_native_registration_r1 *r,
                          const struct df_nc05_native_identity_r1 *observed)
{
    return r->abi == DF_NC05_NATIVE_ABI_R1 && identity_equal(observed, &r->expected) &&
           memcmp(r->profile, profile_pin, sizeof(profile_pin)) == 0 &&
           memcmp(r->schedule, schedule_pin, sizeof(schedule_pin)) == 0 &&
           nonzero_pin(r->release) && nonzero_pin(r->host_epoch) &&
           nonzero_pin(r->attempt) && nonzero_pin(r->registration) &&
           nonzero_pin(r->prearmed_observer) && nonzero_pin(r->protected_fixture);
}

int wmain(int argc, wchar_t **unused_argv)
{
    struct df_nc05_native_identity_r1 first, last;
    struct df_nc05_native_registration_r1 binding;
    (void)unused_argv;
    if (argc != 1) return HOLD_INVOCATION;
    if (!capture_identity(&first)) return HOLD_IDENTITY;

    /* The registration backend can verify Ed25519; initialize before it can run. */
    const int sodium_status = sodium_init();
    if (sodium_status != 0 && sodium_status != 1) return HOLD_CRYPTO_INITIALIZATION;

    memset(&binding, 0, sizeof(binding));
    if (!df_nc05_native_read_registration_r1(&first, &binding) ||
        !exact_binding(&binding, &first))
        return HOLD_BINDING;
    if (!capture_identity(&last) || !identity_equal(&first, &last))
        return HOLD_IDENTITY;

    /* Mandatory link seam: the provider must independently bind effective
       rights, revocation, one-use and effect at actual use. Our repeated
       snapshots cannot establish token continuity outside their cuts. */
    df_nc05_native_attempt_frozen_fixture_once_r1(&binding, &last);
    return HOLD_PROVIDER_RETURNED;
}
