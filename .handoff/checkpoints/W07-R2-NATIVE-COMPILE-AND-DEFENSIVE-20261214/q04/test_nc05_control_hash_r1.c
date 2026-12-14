/* Synthetic only. First four vectors: pinned 4882b1b q04-commitment-known-answers.json;
 * last: #17 test_nc05_consume.py setup, tick 12. No controller or grant. */
#include <windows.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
BOOL df_nc05_control_hash_r1(const BYTE *, size_t, BYTE out[32]);

static const char *const vectors[][2] = {
    {"000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f0000000000000001",
     "fb8479543b02a67e83a2db6c58ac451a53f0bbc445b11169872aafdf0d8000ca"},
    {"000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f0102030405060708",
     "c76adeb04613680d4007fed13e3a6576e2f54df2817576b70de61aa3a67f370d"},
    {"ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff7ffffffffffffffe",
     "33f6bc41d32965ef6b39e641acaf822caae72b59bd93a9041b957d988835f2d0"},
    {"0101010101010101010101010101010101010101010101010101010101010101000000000000000c",
     "19705ee0b581751796af069703f37cf4d924a7a30a42bb294d5d22993ca10c0c"},
    {"1d11f0a53baa37974d14c1996ac9c7556cb11489ed0518ecc10ecc538df9074d000000000000000c",
     "9b568c354a17f36be78a086034c44a47ebd5ba3a2293554e1bbc0bc81c8b353a"},
};
static unsigned nibble(char c)
{
    return (unsigned)(c >= 'a' ? c - 'a' + 10 : c - '0');
}
static void decode(BYTE *p, const char *s)
{
    while (*s) {
        *p++ = (BYTE)(16u * nibble(s[0]) + nibble(s[1]));
        s += 2;
    }
}
#define CHECK(x) do { if (!(x)) { printf("FAIL line %d\n", __LINE__); return 1; } } while (0)
int main(void)
{
    BYTE buf[128] = {0}, saved[128], expected[32], out[32], prior[32];
    BYTE *p = buf + 32;
    size_t i;
    memcpy(p, "NC05.committed.v1", 17);
    for (i = 0; i < sizeof(vectors) / sizeof(vectors[0]); ++i) {
        decode(p+17, vectors[i][0]);
        decode(expected, vectors[i][1]);
        memcpy(saved, buf, sizeof(buf));
        CHECK(df_nc05_control_hash_r1(p, 57, out) == TRUE);
        CHECK(!memcmp(out, expected, 32) && !memcmp(saved, buf, sizeof(buf)));
    }
    memset(prior, 0xa5, 32);
    memcpy(out, prior, 32);
#define DENY(a,n) CHECK(df_nc05_control_hash_r1((a),(n),out) == FALSE && !memcmp(out,prior,32))
    DENY(NULL,57);
    CHECK(!df_nc05_control_hash_r1(p,57,NULL));
    DENY(p,56); DENY(p,58); DENY(p,SIZE_MAX);
    CHECK(!df_nc05_control_hash_r1(p,57,p));
    CHECK(!df_nc05_control_hash_r1(p,57,p-31));
    CHECK(!df_nc05_control_hash_r1(p,57,p+56));
    CHECK(!memcmp(saved,buf,sizeof(buf)));
    CHECK(df_nc05_control_hash_r1(p,57,p-32) && !memcmp(p-32,expected,32));
    CHECK(df_nc05_control_hash_r1(p,57,p+57) && !memcmp(p+57,expected,32));
    p[0] ^= 1; DENY(p,57); p[0] ^= 1;
    memset(p+17,0,32); DENY(p,57);
    memcpy(p+17,saved+49,32);
    memset(p+49,0,8); DENY(p,57);
    memset(p+49,0xff,8); p[49]=0x7f; DENY(p,57);
    p[49]=0x80; DENY(p,57);
#ifdef NC05_KAT_LINUX_ONLY
    /* Linux-only test translation unit injects API failures. */
    for (i=1; i<=4; ++i) {
        nc05_fault=(int)i;
        DENY(saved+32,57);
    }
#endif
    puts("PASS 5 synthetic known answers, 13 refusals, 2 adjacency; digest only");
    return 0;
}
