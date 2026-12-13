#ifndef DF_NC05_DUAL_TEST_CARRIER_R1_H
#define DF_NC05_DUAL_TEST_CARRIER_R1_H
#include "nc05_dual_witness_r1.h"

typedef struct df_nc05_dual_carrier_record_r1 {
    BYTE magic[8];
    DWORD size, role;
    struct df_nc05_dual_witness_plan_r1 plan;
} df_nc05_dual_carrier_record_r1;

/* Witness-only supervisor adapter. Caller is independently approved and holds
 * both real role processes/tokens via an existing normal login launcher, not
 * by looking up caller PIDs. Before publishing it places only PROCESS_QUERY_
 * LIMITED_INFORMATION|SYNCHRONIZE and TOKEN_QUERY peer duplicates in each
 * immutable target process. The two arguments contain the HANDLE VALUES in
 * those already held target processes, NOT handles in the publisher. Caller
 * validates the permissions and primary association of these target objects;
 * witness never opens peer process/token by PID. No credentials accepted.
 * One common same-session 2 s deadline. Fresh exact objects, no overwrite.
 * Keep successful objects held until independently observed role exits;
 * caller invokes release exactly once afterward. No test-case replay. */
BOOL df_nc05_dual_test_publish_once_r1(
    const struct df_nc05_dual_witness_plan_r1 *server,
    const struct df_nc05_dual_witness_plan_r1 *client);
BOOL df_nc05_dual_test_release_r1(void);
#endif
