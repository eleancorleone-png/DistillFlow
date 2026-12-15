/* Source only: prospective personal NC05 registration readback candidate.
 * No registrar identity is shipped. A qualified static dependency closure
 * and independently held actual originals are mandatory before native use.
 * Never implement PR #16 activation/provider symbols from this result.
 */
#include "nc05_held_registration_review_r1.h"
#include "registration_wire_view.h"
#include <bcrypt.h>
#include <sodium.h>
#include <stdint.h>
#include <string.h>

/* Intentionally undefined. A separately approved release must bind this
 * immutable, purpose-specific Ed25519 public root; no defaults, environment,
 * wire key, dynamic trust lookup, synthetic root or fallback algorithm.
 * sodium_init and the exact crypto provider closure belong to the trusted
 * carrier, not to this readback component.
 */
extern const BYTE df_nc05_qualified_registrar_ed25519_root_r1[crypto_sign_PUBLICKEYBYTES];

_Static_assert(NC05_WIRE_BYTES == 480, "wire frame size");
_Static_assert(DF_NC05_REG_BYTES == 480, "reader frame size");
_Static_assert(NC05_WIRE_SIGNED_BYTES == 416, "wire signed frame size");
_Static_assert(DF_NC05_REG_SIGNED == 416, "reader signed frame size");
_Static_assert(SECURITY_MAX_SID_SIZE == 68, "wire SID slot changed");
_Static_assert(crypto_sign_PUBLICKEYBYTES == 32, "Ed25519 public key width");
_Static_assert(crypto_sign_BYTES == DF_NC05_REG_SIGNATURE, "Ed25519 signature width");

static const BYTE profile[32] = {
    0xd0,0x10,0x0c,0xed,0xfe,0x80,0x6f,0x81,0xc4,0xb5,0xf3,0xc9,0x83,0xdc,0x99,0x64,
    0x96,0x1f,0x65,0x5e,0x72,0x58,0x38,0x6e,0x39,0x7a,0x6b,0x05,0x2a,0xd1,0xb9,0x78
};
static const BYTE schedule[32] = {
    0x71,0x94,0xfb,0x95,0x1e,0x4f,0xf7,0x67,0x04,0xb9,0xf0,0x8d,0xa4,0x8e,0x6e,0x38,
    0x98,0x17,0xa7,0x3b,0xfd,0xd6,0x1d,0xba,0x22,0xbd,0x2a,0x5d,0x8e,0x88,0xfc,0x83
};

static uint32_t le32(const BYTE *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static BOOL nonzero(const BYTE *p, size_t len)
{
    size_t i;
    for (i = 0; i < len; ++i)
        if (p[i] != 0) return TRUE;
    return FALSE;
}

static BOOL pin32(const BYTE *wire, const BYTE *expected)
{
    return nonzero(expected, 32) && memcmp(wire, expected, 32) == 0;
}

static BOOL luid_wire(const BYTE *p, const LUID *expected)
{
    return le32(p) == expected->LowPart && le32(p + 4) == (uint32_t)expected->HighPart;
}

static BOOL identity_wire(const BYTE raw[DF_NC05_REG_BYTES],
                          const struct df_nc05_native_identity_r1 *id)
{
    const DWORD n = id->sid_size;
    return id->process_id != 0 && id->session_id != 0 &&
           n >= 8u && n <= (DWORD)sizeof(id->sid) &&
           le32(raw + 16) == id->process_id && le32(raw + 20) == id->session_id &&
           le32(raw + 24) == n &&
           luid_wire(raw + 28, &id->token_id) &&
           luid_wire(raw + 36, &id->authentication_id) &&
           luid_wire(raw + 44, &id->modified_id) &&
           le32(raw + 52) == id->process_birth.dwLowDateTime &&
           le32(raw + 56) == id->process_birth.dwHighDateTime &&
           (id->process_birth.dwLowDateTime != 0 || id->process_birth.dwHighDateTime != 0) &&
           memcmp(raw + 60, id->sid, n) == 0 &&
           !nonzero(raw + 60 + n, sizeof(id->sid) - (size_t)n);
}

static BOOL same_original(HANDLE object, const FILE_ID_INFO *pin)
{
    FILE_ID_INFO current;
    FILE_ATTRIBUTE_TAG_INFO attrs;
    FILE_STANDARD_INFO std;
    DWORD flags;
    return pin->VolumeSerialNumber != 0 &&
           nonzero(pin->FileId.Identifier, sizeof(pin->FileId.Identifier)) &&
           GetFileType(object) == FILE_TYPE_DISK &&
           GetHandleInformation(object, &flags) && !(flags & HANDLE_FLAG_INHERIT) &&
           GetFileInformationByHandleEx(object, FileIdInfo, &current, (DWORD)sizeof(current)) &&
           current.VolumeSerialNumber == pin->VolumeSerialNumber &&
           memcmp(current.FileId.Identifier, pin->FileId.Identifier, sizeof(current.FileId.Identifier)) == 0 &&
           GetFileInformationByHandleEx(object, FileAttributeTagInfo, &attrs, (DWORD)sizeof(attrs)) &&
           !(attrs.FileAttributes & (FILE_ATTRIBUTE_DIRECTORY | FILE_ATTRIBUTE_REPARSE_POINT)) &&
           GetFileInformationByHandleEx(object, FileStandardInfo, &std, (DWORD)sizeof(std)) &&
           !std.Directory && !std.DeletePending && std.NumberOfLinks == 1 &&
           std.EndOfFile.QuadPart == DF_NC05_REG_BYTES;
}

static BOOL cursor_matches(HANDLE object, LONGLONG expected)
{
    LARGE_INTEGER zero = {0}, current;
    return SetFilePointerEx(object, zero, &current, FILE_CURRENT) &&
           current.QuadPart == expected;
}

static BOOL hash_original(BYTE raw[DF_NC05_REG_BYTES], BYTE out[32])
{
    BCRYPT_ALG_HANDLE sha = NULL;
    BOOL ok;
    if (!BCRYPT_SUCCESS(BCryptOpenAlgorithmProvider(&sha, BCRYPT_SHA256_ALGORITHM,
                                                     MS_PRIMITIVE_PROVIDER, 0)))
        return FALSE;
    ok = BCRYPT_SUCCESS(BCryptHash(sha, NULL, 0, raw, DF_NC05_REG_BYTES, out, 32));
    return BCRYPT_SUCCESS(BCryptCloseAlgorithmProvider(sha, 0)) && ok;
}

enum df_nc05_reg_review df_nc05_review_held_registration_candidate_r1(
    HANDLE borrowed_original,
    const struct df_nc05_reg_original_pins_r1 *pins,
    const struct df_nc05_native_identity_r1 *observed)
{
    BYTE raw[DF_NC05_REG_BYTES], found[32];
    DWORD got = 0;
    struct nc05_registration_wire_view view;

    if (borrowed_original == NULL || borrowed_original == INVALID_HANDLE_VALUE ||
        pins == NULL || observed == NULL ||
        !nonzero(pins->exact_signed_original, sizeof(pins->exact_signed_original)))
        return DF_NC05_REG_HOLD_ARGUMENT;
    if (!same_original(borrowed_original, &pins->object) ||
        !cursor_matches(borrowed_original, 0) ||
        !ReadFile(borrowed_original, raw, (DWORD)sizeof(raw), &got, NULL) ||
        got != (DWORD)sizeof(raw) ||
        !cursor_matches(borrowed_original, DF_NC05_REG_BYTES) ||
        !same_original(borrowed_original, &pins->object))
        return DF_NC05_REG_HOLD_ORIGINAL;

    /* Version 1, action 1 = prospective personal NC05 registration readback. */
    if (!nc05_registration_wire_view_r1(raw, sizeof(raw), &view) ||
        !identity_wire(raw, observed) || !identity_wire(raw, &pins->executor) ||
        !pin32(view.profile, profile) || !pin32(view.schedule, schedule) ||
        !pin32(view.release, pins->release) || !pin32(view.host_epoch, pins->host_epoch) ||
        !pin32(view.attempt, pins->attempt) || !pin32(view.generation, pins->registration_generation) ||
        !pin32(view.observer, pins->prearmed_observer) || !pin32(view.fixture, pins->protected_fixture) ||
        !pin32(view.rights, pins->effective_rights))
        return DF_NC05_REG_HOLD_CONTEXT;
    if (!hash_original(raw, found) || !pin32(found, pins->exact_signed_original))
        return DF_NC05_REG_HOLD_DIGEST;
    if (!nonzero(df_nc05_qualified_registrar_ed25519_root_r1, crypto_sign_PUBLICKEYBYTES) ||
        crypto_sign_verify_detached(view.signature, raw,
            DF_NC05_REG_SIGNED, df_nc05_qualified_registrar_ed25519_root_r1) != 0)
        return DF_NC05_REG_HOLD_SIGNATURE;

    return DF_NC05_REG_HOLD_MATCHED_CANDIDATE_ONLY;
}
