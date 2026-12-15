#ifndef DF_Q04_SLOT_R15_H
#define DF_Q04_SLOT_R15_H
#include "nc05_guard_ports_r1.h"

/* Controller-private, not wire or a registration API. Bind statically.
 * The two sources below must be independent. No caller-supplied address,
 * packet digest, ACK, fake "verified" flag or fallback is an authority. */
struct r15_peer {
    HANDLE endpoint;
    ULONGLONG deadline;
    struct df_nc05_native_registration_r1 reg;
};
struct r15_cut {
    struct df_nc05_guard_proof_r1 proof;
    HANDLE endpoint;
    BYTE identity[32], issuer[32], executor[32], custodian[32], observer[32], grant_hash[32];
    int64_t tick;
};
/* Required, deliberately undefined. Independently authenticate and retain
 * the pre-existing durable outer admission per nc05_guard_ports_r1.h, matching
 * THIS transport endpoint and live parties, full #17 pins and exact protected
 * ledger. Reauthenticate every call, including the trusted time, history,
 * revocation and still-held registration. Transaction-free, all-or-nothing:
 * initial FALSE means no loan, TRUE until explicitly rejected/retired.
 * No allocation of new authority, transport lookup or escrow by client ID.
 * A failed refresh never frees or restores eligibility. */
BOOL df_nc05_authenticated_held_cut_r15(struct r15_cut *out);
/* Internal, dedicated controller process only. */
BOOL df_nc05_receive_match_r15(void);
BOOL df_nc05_refresh_peer_r15(struct r15_peer *out);
/* TRUE means coherent local retirement only, never terminal/effect evidence. */
BOOL df_nc05_join_r15(void);
#endif
