#ifndef DF_NC05_DUAL_PRIMARY_ASSOC_R1_H
#define DF_NC05_DUAL_PRIMARY_ASSOC_R1_H
#include "nc05_dual_supervisor_r2.h"

enum df_dual_assoc_status_r1 {
    DF_DUAL_ASSOC_HOLD_R1=0, DF_DUAL_ASSOC_MATCH_R1,
    DF_DUAL_ASSOC_BAD_INPUT_R1, DF_DUAL_ASSOC_DEADLINE_R1,
    DF_DUAL_ASSOC_PROCESS_EXITED_R1, DF_DUAL_ASSOC_PROCESS_PIN_R1,
    DF_DUAL_ASSOC_PROCESS_UNAVAILABLE_R1, DF_DUAL_ASSOC_OPEN_DENIED_R1,
    DF_DUAL_ASSOC_OPEN_UNAVAILABLE_R1, DF_DUAL_ASSOC_NO_OBJECT_MATCH_R1,
    DF_DUAL_ASSOC_TOKEN_UNAVAILABLE_R1, DF_DUAL_ASSOC_NOT_PRIMARY_R1,
    DF_DUAL_ASSOC_CLOSE_UNKNOWN_R1
};

/* Inactive, one role and one gate. holder independently authenticates the
 * live #34 owned process, correct attempt and custody, retained query-only
 * token and deadline. Borrowed handles stay open and unreassigned during the
 * call. Takes no PID or worker-supplied handle; never emits or closes loans.
 * Only checks a point-in-time association. Not identity/role authorization,
 * custody, peer grants, an implementation of the #34 ports, or acceptance. */
enum df_dual_assoc_status_r1 df_dual_compare_current_primary_r1(
    const struct df_dual_owned_r2 *owned, HANDLE retained_primary_query,
    ULONGLONG exclusive_deadline, DWORD *win32_error);
#endif
