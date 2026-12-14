#ifndef DF_Q04_OBSERVER_PRIVATE_CUT_R1_H
#define DF_Q04_OBSERVER_PRIVATE_CUT_R1_H
#include "nc05_terminal_observer_r1.h"
#include "q04_cut_bytes_r1.h"

/* Private to a separately admitted, already-prearmed in-process observer.
 * NOT a wire type. Only the trusted holder may supply the stable, borrowed
 * references and independently bound source / attempt / manifest pins.
 * It retains all handles, verifies membership, ancestry and deadlines, and
 * owns the private destination. These preconditions are NOT proven here. */
struct df_q04_held_cut_input_r1 {
    HANDLE borrowed_job;
    struct df_q04_obs_process_pin process[DF_Q04_NC05_TERMINAL_ROWS];
    struct q04_cut_pins binding;
};

enum df_q04_cut_hold_r1 {
    DF_Q04_CUT_HOLD_INPUT = 1,
    DF_Q04_CUT_HOLD_SAMPLE,
    DF_Q04_CUT_HOLD_ENCODING,
    DF_Q04_CUT_HOLD_PRIVATE_BYTES_ONLY
};

struct df_q04_private_cut_r1 {
    enum df_q04_obs_status sample_status;
    size_t length;
    struct q04_cut_bytes payload;
};

/* Caller-owned, disjoint output; bytes are sensitive, never a receipt.
 * Only HOLD_PRIVATE_BYTES_ONLY carries bytes. Even a live process can be
 * represented; no conclusion about termination, custody or authorization. */
enum df_q04_cut_hold_r1 df_q04_observer_private_cut_r1(
    const struct df_q04_held_cut_input_r1 *held,
    struct df_q04_private_cut_r1 *out);
#endif
