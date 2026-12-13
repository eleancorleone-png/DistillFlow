#ifndef DF_Q04_K_PR44_ADAPTER_R1_H
#define DF_Q04_K_PR44_ADAPTER_R1_H
#include "q04_k_capture_one_r1.h"
#include "q04_overlapped_eof_r1.h"

/* Dormant holder-owned join. A trusted carrier zero-initializes the entire
 * object once and supplies immutable, approved borrowed pins. This is not a
 * registration format, trust source, selector, durable spend or authority.
 * Keep the object at its original address and the pins and handles live and
 * unchanged. The same holder serializes all operations through terminal
 * confirmation and private disposition. Public calls reject overlap; a clear
 * operation guard does not imply kernel completion. Do not call the underlying
 * adapter directly on this context. Never access raw/request memory,
 * clear, recycle, or close while the kernel may still retain the request. */
struct df_q04_k_pr44_holder_r1 {
    const struct df_q04_k_capture_pin_r1 *exact_k_pin;
    const struct df_q04_ovl_pin_r1 *exact_overlapped_pin;
    volatile LONG operation_busy;
    volatile LONG spent;
    struct df_q04_ovl_context_r1 context;
    struct df_q04_ovl_raw_r1 private_sample;
};
/* Only after real K claim/custody checks, which are not supplied here.
 * raw is writable disjoint K scratch (34 bytes), not a completion buffer.
 * A fresh shaped call sets only *got=0 unless success; reentry touches neither.
 * A rejection does not authorize retry. */
enum df_q04_k_read_r1 df_q04_k_pr44_read_once_r1(
    struct df_q04_k_pr44_holder_r1 *,const struct df_q04_k_capture_pin_r1 *,
    BYTE *,DWORD,DWORD *);
/* Holder only: zero-wait completion check; never read, recancel, or accept. */
BOOL df_q04_k_pr44_try_reap_once_cut_r1(struct df_q04_k_pr44_holder_r1 *);
/* Holder only, after authorized private preservation or rejection. Does not
 * reset one-shot state, close handles, or infer disposition from OS signals. */
BOOL df_q04_k_pr44_retire_after_private_disposition_r1(struct df_q04_k_pr44_holder_r1 *);
#endif
