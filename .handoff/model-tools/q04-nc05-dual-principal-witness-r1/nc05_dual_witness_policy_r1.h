#ifndef DF_NC05_DUAL_WITNESS_POLICY_R1_H
#define DF_NC05_DUAL_WITNESS_POLICY_R1_H
#include "nc05_dual_witness_r1.h"
#include <string.h>

static inline BOOL df_dual_nonzero_r1(const BYTE pin[32]) {
    unsigned i;
    BYTE any=0;
    for(i=0;i<32u;i++) any=(BYTE)(any|pin[i]);
    return any!=0;
}
static inline BOOL df_dual_principal_shape_r1(const struct df_nc05_native_identity_r1 *i) {
    return i->process_id && i->session_id && i->sid_size >= 8u &&
        i->sid_size <= SECURITY_MAX_SID_SIZE && i->sid_size == 8u + 4u*i->sid[1] &&
        (i->process_birth.dwHighDateTime || i->process_birth.dwLowDateTime);
}
static inline BOOL df_dual_plan_scope_r1(const struct df_nc05_dual_witness_plan_r1 *p,
                                      ULONGLONG now, ULONGLONG hard_end) {
    return p && now < p->deadline && p->deadline <= hard_end && p->deadline-now <= 2000u &&
        p->held_peer_process && p->held_peer_process != INVALID_HANDLE_VALUE &&
        p->held_peer_primary_query && p->held_peer_primary_query != INVALID_HANDLE_VALUE &&
        p->held_peer_process != p->held_peer_primary_query &&
        df_dual_nonzero_r1(p->release) && df_dual_nonzero_r1(p->attempt) &&
        df_dual_principal_shape_r1(&p->controller) && df_dual_principal_shape_r1(&p->executor) &&
        p->controller.process_id != p->executor.process_id &&
        (p->controller.sid_size != p->executor.sid_size ||
         memcmp(p->controller.sid,p->executor.sid,p->controller.sid_size)!=0);
}
static inline void df_dual_request_r1(BYTE out[DF_NC05_IPC_REQUEST_SIZE_R1]) {
    memcpy(out, DF_NC05_IPC_REQUEST_MARK_R1, DF_NC05_IPC_MAGIC_SIZE_R1);
    memset(out+DF_NC05_IPC_MAGIC_SIZE_R1, 0xa5,
           DF_NC05_IPC_REQUEST_SIZE_R1-DF_NC05_IPC_MAGIC_SIZE_R1);
}
#endif
