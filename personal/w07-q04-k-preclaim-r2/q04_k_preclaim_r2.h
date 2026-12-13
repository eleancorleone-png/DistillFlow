#ifndef DF_Q04_K_PRECLAIM_R2_H
#define DF_Q04_K_PRECLAIM_R2_H
#include "q04_k_context_capture_r1.h"

/* Trusted carrier only; not a registration source. Initialize once. Both
 * witnesses are retained noninheritable handles supplied by existing
 * protected registration for this exact reader and private event. Never
 * construct witnesses from a request or rebind while active or retained.
 * Equality does not prove flags, exclusivity, writer closure or authority.
 * All storage including opaque authority remains stable and disjoint. */
struct df_q04_k_preclaim_r2 {
    struct df_q04_k_context_r1 k;
    HANDLE registered_reader;
    HANDLE registered_event;
};
/* Same holder guard spans local predicate, protected claim, read and AFTER.
 * Providers must be bounded and cannot reenter holder APIs. Uncertain claim
 * or pending completion permits no replay. A clear guard is not retirement. */
enum df_q04_k_result_r1 df_q04_k_capture_context_preclaim_once_r2(
    struct df_q04_k_preclaim_r2 *,const struct df_q04_k_capture_pin_r1 *,
    struct df_q04_k_private_sample_r1 *);
#endif
