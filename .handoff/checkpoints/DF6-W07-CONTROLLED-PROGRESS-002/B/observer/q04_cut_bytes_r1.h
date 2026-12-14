/* Pure value adapter, offline. Include after the frozen terminal cut types.
 * Does not take process/job handles. The caller owns stable non-overlapping
 * value buffers for this call. Pins must come from outside the sample.
 * A nonzero byte count means serialized, NEVER terminal or authorized.
 * No output goes to stdout or to disk. Keep the result private. */
#ifndef Q04_CUT_BYTES_R1
#define Q04_CUT_BYTES_R1
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
enum { Q04_CUT_CAP = 1024 };
struct q04_cut_pins { uint8_t source[32], attempt[32], manifest[32]; };
struct q04_cut_bytes { char data[Q04_CUT_CAP]; };

static inline int q04_cut_pin_hex(const uint8_t pin[32], char text[65])
{
    static const char digits[] = "0123456789abcdef";
    unsigned int any = 0;
    size_t i;
    for (i = 0; i < 32; ++i) {
        any |= pin[i];
        text[i*2] = digits[pin[i] >> 4];
        text[i*2+1] = digits[pin[i] & 15];
    }
    text[64] = 0;
    return any != 0;
}

static inline size_t q04_cut_encode_r1(enum df_q04_obs_status status,
    const struct df_q04_obs_terminal_cut *cut, const struct q04_cut_pins *pins,
    struct q04_cut_bytes *out)
{
    char source[65], attempt[65], manifest[65], buf[Q04_CUT_CAP];
    size_t used = 0, i, j;
    if (!out) return 0;
    memset(out, 0, sizeof(*out));
    if (status != DF_Q04_OBS_SAMPLE_ONLY || !cut || !pins ||
        cut->job_active > cut->job_total ||
        cut->job_limit_terminated > cut->job_total ||
        !q04_cut_pin_hex(pins->source, source) ||
        !q04_cut_pin_hex(pins->attempt, attempt) ||
        !q04_cut_pin_hex(pins->manifest, manifest)) return 0;
    _Static_assert(DF_Q04_NC05_TERMINAL_ROWS == 3, "fixed three-row projection");
    _Static_assert(sizeof(cut->rows[0].pid) == 4, "DWORD");
#define Q04_CUT_ADD(...) do { \
    int n_ = snprintf(buf + used, sizeof(buf) - used, __VA_ARGS__); \
    if (n_ <= 0 || (size_t)n_ >= sizeof(buf) - used) return 0; \
    used += (size_t)n_; \
} while (0)
    Q04_CUT_ADD("{\"job\":{\"active\":%u,\"limit_terminated\":%u,\"total\":%u},"
                "\"pins\":{\"attempt\":\"%s\",\"manifest\":\"%s\",\"source\":\"%s\"},\"rows\":[",
                (unsigned)cut->job_active, (unsigned)cut->job_limit_terminated,
                (unsigned)cut->job_total, attempt, manifest, source);
    for (i = 0; i < 3; ++i) {
        const struct df_q04_obs_process_sample *r = &cut->rows[i];
        if (!r->pid || !r->creation_filetime ||
            (r->signaled != 0 && r->signaled != 1)) return 0;
        for (j = 0; j < i; ++j) if (r->pid == cut->rows[j].pid) return 0;
        Q04_CUT_ADD("%s{\"creation_filetime\":\"%016llx\",", i ? "," : "",
                    (unsigned long long)r->creation_filetime);
        if (r->signaled) {
            if (!r->exit_filetime) return 0;
            Q04_CUT_ADD("\"exit_code\":%u,\"exit_filetime\":\"%016llx\",",
                        (unsigned)r->exit_code, (unsigned long long)r->exit_filetime);
        } else {
            if (r->exit_filetime || r->exit_code) return 0;
            Q04_CUT_ADD("\"exit_code\":null,\"exit_filetime\":null,");
        }
        Q04_CUT_ADD("\"pid\":%u,\"signaled\":%s}", (unsigned)r->pid,
                    r->signaled ? "true" : "false");
    }
    Q04_CUT_ADD("],\"schema\":\"q04.nc05.terminal-cut.v1\"}");
#undef Q04_CUT_ADD
    memcpy(out->data, buf, used);
    return used;
}
#endif
