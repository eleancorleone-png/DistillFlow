/* No entry point, provider lookup, transport, persistence or dispatch. */
#include "observer_private_cut_r1.h"

static int pin_present(const uint8_t pin[32])
{
    static const uint8_t zero[32] = {0};
    return memcmp(pin, zero, sizeof(zero)) != 0;
}

enum df_q04_cut_hold_r1 df_q04_observer_private_cut_r1(
    const struct df_q04_held_cut_input_r1 *held,
    struct df_q04_private_cut_r1 *out)
{
    struct df_q04_obs_terminal_cut cut;
    if (out == NULL) return DF_Q04_CUT_HOLD_INPUT;
    memset(out, 0, sizeof(*out));
    out->sample_status = DF_Q04_OBS_HOLD_INPUT;
    if (held == NULL || !pin_present(held->binding.source) ||
        !pin_present(held->binding.attempt) ||
        !pin_present(held->binding.manifest)) return DF_Q04_CUT_HOLD_INPUT;

    /* Use the original held-reference reader exactly once. Never take
     * sample status, the cut itself or any exit code from an input packet. */
    out->sample_status = df_q04_nc05_observe_terminal_cut(
        held->borrowed_job, held->process, DF_Q04_NC05_TERMINAL_ROWS, &cut);
    if (out->sample_status != DF_Q04_OBS_SAMPLE_ONLY)
        return DF_Q04_CUT_HOLD_SAMPLE;

    out->length = q04_cut_encode_r1(
        out->sample_status, &cut, &held->binding, &out->payload);
    if (out->length == 0 || out->length >= sizeof(out->payload.data)) {
        memset(&out->payload, 0, sizeof(out->payload));
        out->length = 0;
        return DF_Q04_CUT_HOLD_ENCODING;
    }
    return DF_Q04_CUT_HOLD_PRIVATE_BYTES_ONLY;
}
