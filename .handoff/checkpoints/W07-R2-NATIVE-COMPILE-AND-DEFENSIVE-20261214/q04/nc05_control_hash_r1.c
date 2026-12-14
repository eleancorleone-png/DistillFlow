/* NC05 #17 receipt digest only, not admission, signing, time or authority.
 * Standalone Windows 10+ C11 TU; link bcrypt.lib. No SQLite dependency.
 * Caller owns stable readable input and a writable, disjoint 32-byte output.
 * Invalid pointers other than NULL are not detectable by this interface.
 * On FALSE leave output unchanged; never use a previous digest on failure. */
#include <windows.h>
#include <bcrypt.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>

BOOL df_nc05_control_hash_r1(const BYTE *src, size_t n, BYTE out[32])
{
    static const BYTE tag[] = "NC05.committed.v1";
    enum { TAG = 17, END_BINDING = 49, TOTAL = 57 };
    BYTE pre[TOTAL], digest[32] = {0};
    static const BYTE zero[32] = {0};
    BCRYPT_ALG_HANDLE alg = NULL;
    uintptr_t a, b;
    uint64_t tick = 0;
    size_t i;
    BOOL ok = FALSE;
    _Static_assert(sizeof(tag) == TAG + 1, "wrong commitment domain");
    if (!src || !out || n != TOTAL) return FALSE;
    a = (uintptr_t)src;
    b = (uintptr_t)out;
    if (a <= b ? b - a < TOTAL : a - b < sizeof(digest)) return FALSE;
    memcpy(pre, src, sizeof(pre));
    if (memcmp(pre, tag, TAG) == 0 && memcmp(pre + TAG, zero, 32) != 0) {
        for (i = END_BINDING; i < TOTAL; ++i) tick = (tick << 8) | pre[i];
        /* Caller separately enforces not_before <= tick < expires. */
        if (tick && tick < (uint64_t)INT64_MAX &&
            BCRYPT_SUCCESS(BCryptOpenAlgorithmProvider(&alg,
                BCRYPT_SHA256_ALGORITHM, MS_PRIMITIVE_PROVIDER, 0))) {
            ok = BCRYPT_SUCCESS(BCryptHash(alg, NULL, 0, pre,
                (ULONG)sizeof(pre), digest, (ULONG)sizeof(digest)));
            if (!BCRYPT_SUCCESS(BCryptCloseAlgorithmProvider(alg, 0))) ok = FALSE;
            if (memcmp(digest, zero, sizeof(digest)) == 0) ok = FALSE;
            if (ok) memcpy(out, digest, sizeof(digest));
        }
    }
    SecureZeroMemory(pre, sizeof(pre));
    SecureZeroMemory(digest, sizeof(digest));
    return ok;
}
