/* NEW Q04 W held-effect R2. Derived from Git blob a44144defc0fc859a1910a742fd4a71aaf1278bd.
 * Alternative source candidate; do NOT install alongside R1 or use it to reissue an attempt.
 * Q04 personal: inactive reader candidate, no process startup or stdout.
 * It observes one pre-approved 33-byte unnamed stream. Transport, authorization,
 * proven process/observer roles and private archive retention are not provided. */
#include <stdint.h>
#include <stddef.h>
#include <string.h>

#if defined(DF_READ33_LINUX_FIXTURE)
#if !defined(__linux__) || defined(_WIN32)
#error test fixture is Linux only
#endif
typedef void *read33_handle;
#define df_q04_read33_once_r2 fixture_read33_once
#define df_q04_read33_wipe_r2 fixture_read33_wipe
#define df_q04_read33_acquire_verified_lease_r1 fixture_acquire_lease
#define df_q04_read33_confirm_verified_lease_r1 fixture_confirm_lease
#define df_q04_read33_consume_and_read_r2 fixture_consume_and_read
#elif defined(_WIN32) && defined(_WIN64)
#include <windows.h>
#include <bcrypt.h>
typedef HANDLE read33_handle;
#else
#error native x64 Windows or explicit Linux declaration fixture only
#endif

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

static int read33_claim_once(void);
static uint64_t read33_now(void);
static int read33_snapshot(read33_handle, struct read33_id *, uint64_t *position);
static int read33_hash(uint8_t raw[READ_CAP], uint8_t digest[DIGEST_BYTES]);

static void wipe(void *data, size_t n)
{
    volatile uint8_t *p=(volatile uint8_t *)data;
    while(n-- != 0) *p++=0;
}
void df_q04_read33_wipe_r2(struct read33_private *out)
{
    if(out != NULL) wipe(out,sizeof(*out));
}
static int nonzero(const uint8_t *b, size_t n)
{
    uint8_t any=0;
    size_t i;
    for(i=0;i<n;++i) any=(uint8_t)(any|b[i]);
    return any != 0;
}
static int identical(const struct read33_id *a, const struct read33_id *b)
{
    return a->volume==b->volume && memcmp(a->id,b->id,sizeof(a->id))==0;
}
static int within(const struct read33_lease *lease)
{
    uint64_t now=read33_now();
    return now != 0 && now < lease->exclusive_until_tick;
}

/* Caller-supplied output is a private, nonoverlapping, writeable buffer owned
 * by the separately approved carrier. No bytes returned on HOLD. On positive
 * result the carrier MUST either preserve the exact bytes and custody receipt
 * through the already-approved private sink, or record HOLD and give no bytes
 * to other roles; then ALWAYS call df_q04_read33_wipe_r2. No other output
 * destination, handoff, persistence, launch, close of borrowed handle or retry.
 * Process-local latch is NOT durable admission. Synchronous I/O may block; the
 * outer approved supervisor must bound lifetime and interpret timeout as HOLD. */
enum df_q04_read33_receipt df_q04_read33_once_r2(
    const void *fixed_private_intent, struct read33_private *out)
{
    struct read33_lease lease={0};
    struct read33_id before={0}, after={0};
    uint64_t pos=0;
    uint8_t raw[READ_CAP]={0}, sha[DIGEST_BYTES]={0};
    uint32_t got=0;
    enum df_q04_read33_receipt result=DF_READ33_HOLD_INPUT;

    df_q04_read33_wipe_r2(out);
    if(!read33_claim_once() || out==NULL || fixed_private_intent==NULL) goto done;
    result=DF_READ33_HOLD_LEASE;
    if(df_q04_read33_acquire_verified_lease_r1(fixed_private_intent,&lease)!=1 ||
       lease.original==NULL || lease.expected.volume==0 ||
       !nonzero(lease.expected.id,sizeof(lease.expected.id)) ||
       !nonzero(lease.expected_sha256,sizeof(lease.expected_sha256)) ||
       !nonzero(lease.attempt,sizeof(lease.attempt)) ||
       !nonzero(lease.observer,sizeof(lease.observer)) ||
       !nonzero(lease.source,sizeof(lease.source)) ||
       !nonzero(lease.authorization,sizeof(lease.authorization)) || !within(&lease))
        goto done;
    result=DF_READ33_HOLD_OBJECT;
    if(!read33_snapshot(lease.original,&before,&pos) ||
       !identical(&before,&lease.expected) || pos!=0 || !within(&lease))
        goto done;
    result=DF_READ33_HOLD_READ;
    {
        const enum read33_effect effect=df_q04_read33_consume_and_read_r2(
            fixed_private_intent,&lease,&before,pos,raw,&got);
        if(effect==READ33_EFFECT_DENIED && got==0 && !nonzero(raw,sizeof(raw))) goto done;
        if(effect!=READ33_EFFECT_COMPLETE) {
            result=DF_READ33_HOLD_EFFECT_UNKNOWN;
            goto done;
        }
        if(got!=SOURCE_BYTES) goto done;
    }
    result=DF_READ33_HOLD_OBJECT;
    if(!read33_snapshot(lease.original,&after,&pos) ||
       !identical(&before,&after) || pos!=SOURCE_BYTES || !within(&lease))
        goto done;
    result=DF_READ33_HOLD_DIGEST;
    if(!read33_hash(raw,sha) || memcmp(sha,lease.expected_sha256,sizeof(sha))!=0)
        goto done;
    result=DF_READ33_HOLD_LEASE;
    if(!within(&lease) ||
       df_q04_read33_confirm_verified_lease_r1(fixed_private_intent,&lease)!=1 ||
       !within(&lease)) goto done;
    memcpy(out->bytes,raw,sizeof(out->bytes));
    memcpy(out->sha256,sha,sizeof(out->sha256));
    result=DF_READ33_OBSERVED_PRIVATE_ONLY;
done:
    wipe(raw,sizeof(raw));
    wipe(sha,sizeof(sha));
    wipe(&lease,sizeof(lease));
    return result;
}

#if !defined(DF_READ33_LINUX_FIXTURE)
static int read33_claim_once(void)
{
    static volatile LONG used=0;
    return InterlockedCompareExchange(&used,1,0)==0;
}
static uint64_t read33_now(void) { return (uint64_t)GetTickCount64(); }
static int read33_snapshot(read33_handle h, struct read33_id *observed, uint64_t *at)
{
    FILE_ID_INFO id;
    FILE_ATTRIBUTE_TAG_INFO tag;
    FILE_STANDARD_INFO info;
    LARGE_INTEGER step, pos;
    DWORD flags;
    step.QuadPart=0;       /* Query current cursor, no reposition or open. */
    if(h==NULL || h==INVALID_HANDLE_VALUE || GetFileType(h)!=FILE_TYPE_DISK ||
       !GetHandleInformation(h,&flags) || (flags&HANDLE_FLAG_INHERIT) ||
       !GetFileInformationByHandleEx(h,FileIdInfo,&id,(DWORD)sizeof(id)) ||
       !GetFileInformationByHandleEx(h,FileAttributeTagInfo,&tag,(DWORD)sizeof(tag)) ||
       (tag.FileAttributes&(FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT)) ||
       tag.ReparseTag!=0 ||
       !GetFileInformationByHandleEx(h,FileStandardInfo,&info,(DWORD)sizeof(info)) ||
       info.Directory || info.DeletePending || info.NumberOfLinks!=1 ||
       info.EndOfFile.QuadPart!=SOURCE_BYTES ||
       !SetFilePointerEx(h,step,&pos,FILE_CURRENT) || pos.QuadPart<0) return 0;
    observed->volume=(uint64_t)id.VolumeSerialNumber;
    memcpy(observed->id,id.FileId.Identifier,sizeof(observed->id));
    *at=(uint64_t)pos.QuadPart;
    return 1;
}
static int read33_hash(uint8_t raw[READ_CAP], uint8_t digest[DIGEST_BYTES])
{
    BCRYPT_ALG_HANDLE sha=NULL;
    int ok;
    if(!BCRYPT_SUCCESS(BCryptOpenAlgorithmProvider(&sha,BCRYPT_SHA256_ALGORITHM,
                                                  MS_PRIMITIVE_PROVIDER,0)))
        return 0;
    ok=BCRYPT_SUCCESS(BCryptHash(sha,NULL,0,raw,SOURCE_BYTES,digest,DIGEST_BYTES));
    return BCRYPT_SUCCESS(BCryptCloseAlgorithmProvider(sha,0)) && ok;
}
#endif
