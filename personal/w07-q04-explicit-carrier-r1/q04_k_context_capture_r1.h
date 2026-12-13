#ifndef DF_Q04_K_CONTEXT_CAPTURE_R1_H
#define DF_Q04_K_CONTEXT_CAPTURE_R1_H
#include "q04_k_pr44_adapter_r1.h"

struct df_q04_k_context_authority_r1; /* provider intentionally unresolved */

/* Zero once before publication; a trusted carrier pins inputs and owns
 * lifetimes. Exact K pin, opaque original authority and the borrowed R2
 * reader must be retained and immutable through ENTRY, the real claim,
 * any pending I/O, AFTER and approved private disposition. Do not bypass
 * the nested holder's public functions, rebind or widen scope. All
 * storage including opaque authority and output is disjoint. The local
 * latch is not authorization, durable claim, or inter-context arbitration. */
struct df_q04_k_context_r1 {
    const struct df_q04_k_capture_pin_r1 *exact_pin;
    const struct df_q04_k_context_authority_r1 *authority;
    struct df_q04_k_pr44_holder_r1 *reader;
    volatile LONG entry_spent;
};

/* Unresolved real provider: bind original current scope/roles/stream/deadline,
 * ENTRY/AFTER and actual protected atomic claim, or refuse. */
BOOL df_q04_k_verify_capture_origin_context_r1(const struct df_q04_k_context_r1 *,
    const struct df_q04_k_capture_pin_r1 *,enum df_q04_k_source_cut_r1);
enum df_q04_k_once_r1 df_q04_k_claim_capture_once_context_r1(
    const struct df_q04_k_context_r1 *,const struct df_q04_k_capture_pin_r1 *,
    const struct df_q04_obs_process_sample *);

/* No registration, W binding, dispatch, private seal or acceptance.
 * Frozen no-context K symbols are not implemented. Pending is not retry. */
enum df_q04_k_result_r1 df_q04_k_capture_context_once_r1(
    struct df_q04_k_context_r1 *,const struct df_q04_k_capture_pin_r1 *,
    struct df_q04_k_private_sample_r1 *);
#endif
