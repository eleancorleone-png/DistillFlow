#ifndef DF_NC05_REGISTRATION_WIRE_VIEW_R1_H
#define DF_NC05_REGISTRATION_WIRE_VIEW_R1_H
#include <stddef.h>
#include <string.h>

/* Pure borrowed view of a candidate frame. A valid shape is not a
 * signature, proven native identity, receipt, lease, or execution authority. */
enum { NC05_WIRE_BYTES = 480, NC05_WIRE_SIGNED_BYTES = 416 };
struct nc05_registration_wire_view {
    const unsigned char *profile, *schedule, *release, *host_epoch, *attempt;
    const unsigned char *generation, *observer, *fixture, *rights, *signature;
};

static inline int nc05_registration_wire_view_r1(
    const unsigned char *p, size_t n, struct nc05_registration_wire_view *out)
{
    static const unsigned char prefix[16] = {
        'N','C','0','5','R','E','G','1', 1,0,0,0, 1,0,0,0
    };
    if (!out) return 0;
    *out = (struct nc05_registration_wire_view){0};
    if (!p || n != NC05_WIRE_BYTES || memcmp(p, prefix, sizeof(prefix)) != 0)
        return 0;
    *out = (struct nc05_registration_wire_view){
        p+128, p+160, p+192, p+224, p+256, p+288, p+320, p+352, p+384,
        p+NC05_WIRE_SIGNED_BYTES
    };
    return 1;
}
#endif
