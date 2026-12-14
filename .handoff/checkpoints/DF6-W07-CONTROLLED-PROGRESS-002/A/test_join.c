#include "q04_join_offline.h"
#include "vectors.h"
#include <stdio.h>
#include <string.h>

int main(void)
{
    struct q04_pins_offline p = {0};
    struct df_nc05_native_registration_r1 r = {0};
    struct df_nc05_use_session_r1 s = {0};
    unsigned count = 0;
    BYTE *reg[] = {r.profile,r.schedule,r.release,r.host_epoch,r.attempt,
                   r.registration,r.prearmed_observer,r.protected_fixture};
    BYTE *pins[] = {p.profile,p.schedule,p.release,p.host_epoch,p.attempt,
                   p.registration,p.prearmed_observer,p.protected_fixture,
                   p.identity,p.issuer,p.executor,p.custodian,p.observer,p.grant_hash};
#define CHECK(expr, expected) do { if ((expr) != (expected)) { \
    fprintf(stderr,"mismatch at line %d\n", __LINE__); return 1; } ++count; } while(0)
#define JOIN(want) CHECK(q04_compare_offline(&p, &r, &s), want)
    CHECK(q04_compare_offline(NULL,&r,&s), Q04_NO_INPUT);
    CHECK(q04_compare_offline(&p,NULL,&s), Q04_NO_INPUT);
    CHECK(q04_compare_offline(&p,&r,NULL), Q04_NO_INPUT);
    p.abi = r.abi = 1;
    for (unsigned v = 0; v < 3; ++v) {
        for (unsigned i = 0; i < 14; ++i) memcpy(pins[i], pin_bytes[v]+32*i, 32);
        for (unsigned i = 0; i < 8; ++i) memcpy(reg[i], pins[i], 32);
        p.generation = s.generation = times[v][0];
        p.not_before = s.not_before = times[v][1];
        p.expires = s.expires = times[v][2];
        memcpy(s.binding, expected_bytes[v], 32);
        JOIN(Q04_PROJECTED_BYTES_EQUAL);
        for (unsigned i = 0; i < 8; ++i) {
            reg[i][31] ^= 1; JOIN(Q04_REGISTRATION_DRIFT); reg[i][31] ^= 1;
        }
        for (unsigned i = 0; i < 14; ++i) {
            pins[i][0] ^= 1;
            JOIN(i < 8 ? Q04_REGISTRATION_DRIFT : Q04_BINDING_DRIFT);
            pins[i][0] ^= 1;
        }
        s.generation--; JOIN(Q04_TIMELINE_DRIFT); s.generation++;
        s.not_before--; JOIN(Q04_TIMELINE_DRIFT); s.not_before++;
        s.expires--; JOIN(Q04_TIMELINE_DRIFT); s.expires++;
        s.binding[31] ^= 1; JOIN(Q04_BINDING_DRIFT); s.binding[31] ^= 1;
        r.abi = 2; JOIN(Q04_REGISTRATION_DRIFT); r.abi = 1;
        /* Same change on both projections must still disagree with the digest. */
        r.attempt[1] ^= 1; p.attempt[1] ^= 1;
        JOIN(Q04_BINDING_DRIFT);
        r.attempt[1] ^= 1; p.attempt[1] ^= 1;
        p.generation = s.generation = -1; JOIN(Q04_BAD_ENCODING);
        p.generation = s.generation = times[v][0];
        /* Duplicated role explicitly fails the existing codec. */
        memcpy(p.executor,p.issuer,32); JOIN(Q04_BAD_ENCODING);
    }
    printf("{\"checks\":%u,\"vectors\":3,\"scope\":\"offline_projection_only\","
           "\"ledger_opened\":false,\"identity_authenticated\":false,"
           "\"authority\":false,\"windows_run\":false,\"qualified\":false}\n",count);
    return 0;
}
