/* Offline interoperability witness only. No permit, registry, OS, or effect APIs. */
#include <stddef.h>
#include <stdint.h>
#include <string.h>

static const char hex[] = "0123456789abcdef";
static const char profile[] = "d0100cedfe806f81c4b5f3c983dc9964961f655e7258386e397a6b052ad1b978";
static const char schedule[] = "7194fb951e4ff76704b9f08da48e6e389817a73bfdd61dba22bd2a5d8e88fc83";
enum { PINS = 14, WIDTH = 32, CAP = 1019 };

static void decimal(char **cursor, uint64_t value) {
    char reverse[20];
    size_t n = 0;
    do {
        reverse[n++] = (char)('0' + value % 10);
        value /= 10;
    } while (value != 0);
    while (n != 0) *(*cursor)++ = reverse[--n];
}

/* Returns length (excluding NUL; no NUL is written); zero on rejection.
 * pins and out must designate non-overlapping buffers of the stated lengths. */
size_t nc05_binding_fixture_bytes(unsigned abi, const unsigned char *pins,
                                  size_t pins_len, uint64_t generation,
                                  uint64_t start, uint64_t end,
                                  char *out, size_t out_cap) {
    static const char prefix[] = "[\"NC05.consume.v1\",1";
    char *p;
    size_t i,j;
    if (abi != 1 || !pins || !out || pins_len != PINS * WIDTH || out_cap < CAP ||
        generation == 0 || generation >= INT64_MAX ||
        start == 0 || start >= end || end > INT64_MAX) return 0;
    for (i = 0; i < PINS; ++i) {
        unsigned any = 0;
        const char *expected = i == 0 ? profile : (i == 1 ? schedule : NULL);
        for (j = 0; j < WIDTH; ++j) {
            const unsigned v = pins[i * WIDTH + j];
            any |= v;
            if (expected && (expected[2*j] != hex[v >> 4] ||
                             expected[2*j+1] != hex[v & 15])) return 0;
        }
        if (!any) return 0;
    }
    for (i = 9; i <= 12; ++i)
        for (j = i+1; j <= 12; ++j)
            if (memcmp(pins+i*WIDTH, pins+j*WIDTH, WIDTH) == 0) return 0;
    memcpy(out, prefix, sizeof(prefix)-1);
    p = out + sizeof(prefix)-1;
    for (i = 0; i < PINS; ++i) {
        *p++ = ','; *p++ = '"';
        for (j = 0; j < WIDTH; ++j) {
            const unsigned v = pins[i*WIDTH+j];
            *p++ = hex[v >> 4]; *p++ = hex[v & 15];
        }
        *p++ = '"';
    }
    *p++ = ','; decimal(&p, generation);
    *p++ = ','; decimal(&p, start);
    *p++ = ','; decimal(&p, end);
    *p++ = ']';
    return (size_t)(p-out);
}
