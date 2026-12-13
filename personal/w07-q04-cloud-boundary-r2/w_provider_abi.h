#ifndef DF_Q04_W_HELD_EFFECT_R2_PRIVATE_PROVIDER_ABI_H
#define DF_Q04_W_HELD_EFFECT_R2_PRIVATE_PROVIDER_ABI_H
#if !defined(_WIN32) || !defined(_WIN64) || defined(DF_READ33_LINUX_FIXTURE)
#error This is the private native x64 Windows provider ABI, not a fixture.
#endif
#include <stddef.h>
#include <stdint.h>
#include <windows.h>
typedef HANDLE read33_handle;

/* Exact declaration extract from read33_held_effect_r2.c SHA256:
 * 55597278c444341797adc1761cf0d4f30d605fd41326ff857e5a1958fb83bdc6
 * For separately authorized provider TUs only. Do not include alongside
 * the consumer C translation unit. This header provides no implementations. */
enum { SOURCE_BYTES=33, READ_CAP=34, DIGEST_BYTES=32 };
enum df_q04_read33_receipt {
    DF_READ33_HOLD_INPUT=0, DF_READ33_HOLD_LEASE, DF_READ33_HOLD_OBJECT,
    DF_READ33_HOLD_READ, DF_READ33_HOLD_DIGEST, DF_READ33_OBSERVED_PRIVATE_ONLY,
    DF_READ33_HOLD_EFFECT_UNKNOWN
};

struct read33_id {
    uint64_t volume;
    uint8_t id[16];
};
struct read33_lease {
    read33_handle original;      /* provider-owned; exactly one independent read cursor */
    struct read33_id expected;
    uint8_t expected_sha256[DIGEST_BYTES];
    uint8_t attempt[DIGEST_BYTES], observer[DIGEST_BYTES], source[DIGEST_BYTES];
    uint8_t authorization[DIGEST_BYTES];
    uint64_t exclusive_until_tick;
};
struct read33_private {
    uint8_t bytes[SOURCE_BYTES], sha256[DIGEST_BYTES];
};

/* These purpose-scoped PRIVATE static linkage ports are intentionally undefined.
 * The carrier owns the exact accepted Observer process/primary token, new active
 * attempt, source/stream provenance, admission/freshness and protected ancestry.
 * It must prove the noninheritable synchronous read-only handle was acquired
 * for this unnamed stream, with an independent zero cursor and no writers,
 * and that K sealed the bytes and W cannot modify/delete the source or parent.
 * No user-controlled IDs/pointers, serialized handles, string/path, claims from
 * the receipt itself, public caller or test implementation in native linkage.
 * Confirm uses current independent source and never repeats file read/open.
 * Borrowed object lifetime and eventual release belong solely to the carrier. */
extern int df_q04_read33_acquire_verified_lease_r1(
    const void *fixed_private_intent, struct read33_lease *);
extern int df_q04_read33_confirm_verified_lease_r1(
    const void *fixed_private_intent, const struct read33_lease *);

/* UNRESOLVED effect boundary, not a pre-read boolean or transferable ticket.
 * Only the registered private source may implement it. On one owner thread:
 * - Bind fixed intent, exact original lease/handle, actual Observer primary token,
 *   active attempt/epoch, authenticated immutable source, unnamed stream and
 *   independent zero cursor. Copying the caller's fields is NOT verification.
 * - Under the actual protected source interlock, independently re-snapshot
 *   original object, stream, position and rights. Verify current grant, expiry,
 *   revocation and durable single consumption at the actual use boundary.
 *   Serialization must span the read; a detached check cannot authorize I/O.
 *   No read if the contract cannot be enforced; no permit returned to W.
 * - Perform at most one synchronous read on lease->original (cap 34);
 *   no reopen, seek, alternate reader, cursor-sharing or retry. Preserve
 *   uncertainty for protected read-only reconciliation on any interruption.
 * - Return DENIED only for proven no read; return COMPLETE only on definite
 *   completed I/O with established use-time authority. All other cases are
 *   UNKNOWN. No status gives permission to try again. Callers still need
 *   the post-read object, digest and independent confirmation below.
 */
enum read33_effect { READ33_EFFECT_UNKNOWN=0, READ33_EFFECT_DENIED=1,
                     READ33_EFFECT_COMPLETE=2 };
extern enum read33_effect df_q04_read33_consume_and_read_r2(
    const void *fixed_private_intent, const struct read33_lease *lease,
    const struct read33_id *before, uint64_t position,
    uint8_t raw[READ_CAP], uint32_t *got);
#endif
