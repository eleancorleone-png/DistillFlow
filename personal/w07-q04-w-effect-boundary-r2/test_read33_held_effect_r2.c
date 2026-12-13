#define DF_READ33_LINUX_FIXTURE 1
#include "read33_held_effect_r2.c"
#include <assert.h>
#include <stdlib.h>

static int token, handle, used, nread, ncap, nconfirm, nhash, nsnapshot, mode;
static int calls;
static uint64_t tick=20;
static int read33_claim_once(void) { return !used++; }
static uint64_t read33_now(void) { return tick; }
static int read33_snapshot(read33_handle h, struct read33_id *id, uint64_t *pos)
{
    assert(h==&handle);
    ++nsnapshot;
    id->volume=1;
    memset(id->id,0x91,sizeof(id->id));
    if((mode==3 && nsnapshot==1) || (mode==7 && nsnapshot==2)) id->id[15]^=0x01;
    *pos=nsnapshot==1 ? (mode==4 ? 7u : 0u) : (mode==8 ? 32u : 33u);
    return mode!=14;
}
/* TEST ONLY. Never implements a native symbol or provides real authorization. */
enum read33_effect fixture_consume_and_read(
    const void *intent, const struct read33_lease *lease,
    const struct read33_id *before, uint64_t pos, uint8_t raw[READ_CAP], uint32_t *got)
{
    assert(++calls==1 && ncap==1 && nsnapshot==1 && nconfirm==0 && nhash==0);
    assert(intent==&token && lease->original==&handle && pos==0 && *got==0);
    assert(identical(before,&lease->expected) && lease->exclusive_until_tick==21);
    assert(lease->observer[31]==0xa2 && lease->source[31]==0xa3);
    assert(lease->attempt[31]==0xa1 && lease->authorization[31]==0xa4);
    assert(lease->expected_sha256[31]==0xd1);
    if(mode==17) return READ33_EFFECT_DENIED;
    if(mode==18) return READ33_EFFECT_UNKNOWN;
    if(mode==19) return (enum read33_effect)17;
    if(mode==20) { ++tick;return READ33_EFFECT_DENIED; }
    assert(++nread==1);
    memset(raw,0x81,READ_CAP);
    *got=mode==5 ? 32u : mode==6 ? 34u : SOURCE_BYTES;
    if(mode==12) return READ33_EFFECT_UNKNOWN;
    if(mode==21) return READ33_EFFECT_DENIED;
    if(mode==22){ *got=0;return READ33_EFFECT_DENIED; }
    if(mode==23) ++tick;
    return READ33_EFFECT_COMPLETE;
}
/* C mock of the locally injected hashing call only; this is NOT a crypto test. */
static int read33_hash(uint8_t raw[READ_CAP], uint8_t digest[DIGEST_BYTES])
{
    assert(raw[0]==0x81 && ++nhash==1);
    memset(digest,0xd1,DIGEST_BYTES);
    if(mode==9) digest[0]^=0x02;
    return mode!=15;
}
int fixture_acquire_lease(const void *p, struct read33_lease *lease)
{
    assert(p==&token && ++ncap==1);
    if(mode==1) return 0;
    lease->original=&handle;
    lease->expected.volume=1;
    memset(lease->expected.id,0x91,sizeof(lease->expected.id));
    memset(lease->expected_sha256,0xd1,sizeof(lease->expected_sha256));
    memset(lease->attempt,0xa1,sizeof(lease->attempt));
    memset(lease->observer,0xa2,sizeof(lease->observer));
    memset(lease->source,0xa3,sizeof(lease->source));
    if(mode!=2) memset(lease->authorization,0xa4,sizeof(lease->authorization));
    lease->exclusive_until_tick=mode==13 ? tick : tick+1;
    return 1;
}
int fixture_confirm_lease(const void *p, const struct read33_lease *lease)
{
    assert(p==&token && ++nconfirm==1 && lease->original==&handle && lease->authorization[0]==0xa4);
    if(mode==11) ++tick;
    return mode!=10;
}

int main(int argc, char **argv)
{
    static const enum df_q04_read33_receipt expected[]={
        DF_READ33_OBSERVED_PRIVATE_ONLY, DF_READ33_HOLD_LEASE,
        DF_READ33_HOLD_LEASE, DF_READ33_HOLD_OBJECT, DF_READ33_HOLD_OBJECT,
        DF_READ33_HOLD_READ, DF_READ33_HOLD_READ, DF_READ33_HOLD_OBJECT,
        DF_READ33_HOLD_OBJECT, DF_READ33_HOLD_DIGEST, DF_READ33_HOLD_LEASE,
        DF_READ33_HOLD_LEASE, DF_READ33_HOLD_EFFECT_UNKNOWN, DF_READ33_HOLD_LEASE,
        DF_READ33_HOLD_OBJECT, DF_READ33_HOLD_DIGEST, DF_READ33_HOLD_INPUT,
        DF_READ33_HOLD_READ, DF_READ33_HOLD_EFFECT_UNKNOWN, DF_READ33_HOLD_EFFECT_UNKNOWN,
        DF_READ33_HOLD_READ, DF_READ33_HOLD_EFFECT_UNKNOWN, DF_READ33_HOLD_EFFECT_UNKNOWN,
        DF_READ33_HOLD_OBJECT
    };
    struct read33_private out;
    enum df_q04_read33_receipt result;
    assert(argc==2);
    mode=atoi(argv[1]);
    assert(mode>=0 && (size_t)mode<sizeof(expected)/sizeof(expected[0]));
    memset(&out,0xe1,sizeof(out));
    result=fixture_read33_once(mode==16?NULL:&token,&out);
    assert(result==expected[mode]);
    assert(ncap==(mode!=16));
    assert(nread==(mode==0 || (mode>=5 && mode<=12) || mode==15 || mode>=21));
    assert(calls==(nread || mode>=17));
    assert(nconfirm==(mode==0 || mode==10 || mode==11));
    if(mode==0) {
        size_t i;
        for(i=0;i<sizeof(out.bytes);++i) assert(out.bytes[i]==0x81);
        for(i=0;i<sizeof(out.sha256);++i) assert(out.sha256[i]==0xd1);
        fixture_read33_wipe(&out);
    }
    assert(!nonzero((const uint8_t *)&out,sizeof(out)));
    memset(&out,0xe1,sizeof(out));
    assert(fixture_read33_once(&token,&out)==DF_READ33_HOLD_INPUT);
    assert(!nonzero((const uint8_t *)&out,sizeof(out)));
    assert(ncap==(mode!=16));
    assert(calls==(nread || mode>=17));
    return 0;
}
