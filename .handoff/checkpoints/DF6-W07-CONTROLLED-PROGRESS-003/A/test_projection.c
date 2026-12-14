/* No guard object or provider is linked into this Linux-only unit test. */
#include "q04_join_offline.h"
#include "nc05_projection_r1.h"
#include "test_constants.h"
#include <stdio.h>

int main(void) {
    struct df_nc05_native_registration_r1 r = {0};
    struct df_nc05_use_session_r1 s = {0};
    struct q04_pins_offline p = {0};
    BYTE *a[] = { r.profile, r.schedule, r.release, r.host_epoch, r.attempt,
        r.registration, r.prearmed_observer, r.protected_fixture };
    BYTE *b[] = { p.profile, p.schedule, p.release, p.host_epoch, p.attempt,
        p.registration, p.prearmed_observer, p.protected_fixture, p.identity,
        p.issuer, p.executor, p.custodian, p.observer, p.grant_hash };
    const BYTE *v[8];
    unsigned count = 0;
#define CHECK(q) do { if (!(q)) { fprintf(stderr,"line %d\n",__LINE__); return 1; } ++count; } while (0)
#define TEST(result) CHECK(q04_compare_offline(&p,&r,&s) == (result))
    for (unsigned i=0;i<14;i++) {
        if (i < 2) memcpy(b[i], fixed[i], 32);
        else memset(b[i], (int)(i+1), 32);
        if (i < 8) { memcpy(a[i], b[i], 32); v[i]=b[i]; }
    }
    memcpy(s.binding, ref17, 32);
    r.abi=p.abi=1;
    s.generation=p.generation=1; s.not_before=p.not_before=1; s.expires=p.expires=2;
    CHECK(nc05_prefix_equal_r1(&r,1,v) && nc05_prefix_valid_r1(&r,&s));
    TEST(Q04_PROJECTED_BYTES_EQUAL);
    for (unsigned i=0;i<8;i++) {
        BYTE saved[32];
        memcpy(saved,a[i],32);
        if (i<2) a[i][31]^=1;
        else memset(a[i],0,32);
        CHECK(!nc05_prefix_equal_r1(&r,1,v));
        memcpy(b[i],a[i],32);
        CHECK(nc05_prefix_equal_r1(&r,1,v));
        CHECK(!nc05_prefix_valid_r1(&r,&s));
        TEST(Q04_BAD_ENCODING);
        memcpy(a[i],saved,32); memcpy(b[i],saved,32);
    }
    s.generation=p.generation=INT64_MAX;
    CHECK(!nc05_prefix_valid_r1(&r,&s));
    TEST(Q04_BAD_ENCODING);
    s.generation=p.generation=1;
    s.expires=p.expires=1;
    CHECK(!nc05_prefix_valid_r1(&r,&s));
    TEST(Q04_BAD_ENCODING);
    s.expires=p.expires=2;
    p.identity[0]^=1;
    CHECK(nc05_prefix_valid_r1(&r,&s));
    TEST(Q04_BINDING_DRIFT); /* The prefix cannot establish the six external pins. */
    printf("{\"offline_comparisons\":%u,\"controller_run\":false,\"qualified\":false}\n",count);
    return 0;
}
