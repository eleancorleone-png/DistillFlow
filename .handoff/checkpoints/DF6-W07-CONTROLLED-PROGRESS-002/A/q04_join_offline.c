#include "q04_join_offline.h"
#include <openssl/sha.h>
#include <string.h>

size_t nc05_binding_fixture_bytes(unsigned, const unsigned char *, size_t,
                                  uint64_t, uint64_t, uint64_t, char *, size_t);

enum q04_comparison q04_compare_offline(
    const struct q04_pins_offline *p,
    const struct df_nc05_native_registration_r1 *r,
    const struct df_nc05_use_session_r1 *s)
{
    BYTE flat[14 * 32], digest[SHA256_DIGEST_LENGTH];
    char serialized[1019];
    size_t i, n;
    if (!p || !r || !s) return Q04_NO_INPUT;
    if (p->abi != r->abi || r->abi != DF_NC05_NATIVE_ABI_R1)
        return Q04_REGISTRATION_DRIFT;
    const BYTE *registered[] = { r->profile, r->schedule, r->release, r->host_epoch,
        r->attempt, r->registration, r->prearmed_observer, r->protected_fixture };
    const BYTE *ordered[] = { p->profile, p->schedule, p->release, p->host_epoch,
        p->attempt, p->registration, p->prearmed_observer, p->protected_fixture,
        p->identity, p->issuer, p->executor, p->custodian, p->observer, p->grant_hash };
    _Static_assert(sizeof(ordered)/sizeof(*ordered) == 14, "pins");
    _Static_assert(sizeof(registered)/sizeof(*registered) == 8, "registration");
    for (i = 0; i < 8; ++i)
        if (memcmp(registered[i], ordered[i], 32)) return Q04_REGISTRATION_DRIFT;
    if (s->generation != p->generation || s->not_before != p->not_before ||
        s->expires != p->expires) return Q04_TIMELINE_DRIFT;
    for (i = 0; i < 14; ++i) memcpy(flat + i * 32, ordered[i], 32);
    n = nc05_binding_fixture_bytes(p->abi, flat, sizeof(flat),
        (uint64_t)p->generation, (uint64_t)p->not_before, (uint64_t)p->expires,
        serialized, sizeof(serialized));
    if (n < 965 || n > sizeof(serialized)) return Q04_BAD_ENCODING;
    if (!SHA256((const unsigned char *)serialized, n, digest)) return Q04_HASH_ERROR;
    if (memcmp(digest, s->binding, sizeof(digest))) return Q04_BINDING_DRIFT;
    return Q04_PROJECTED_BYTES_EQUAL;
}
