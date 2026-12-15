/* Private to the executor's one-shot byte lender. The already-confirmed
 * enrollment retains this SYNCHRONIZE reference across the process lifetime.
 * No PID lookup, extra channel operation, deadline extension or result.
 * The controller checks liveness, never waits for executor termination. */
static HANDLE held_controller;
static ULONGLONG held_until;
void df_nc05_peer_hold_r15(void)
{
    HANDLE h=held_controller;
    ULONGLONG now;
    held_controller=NULL; /* spend the sole hold even on ambiguity */
    if (!h || h==INVALID_HANDLE_VALUE ||
        df_nc05_ipc_client_observation_r1()!=DF_NC05_IPC_LOCAL_ACK_CLUE_ONLY_R1) return;
    now=d_tick();
    if (now<held_until && held_until-now<=DF_NC05_IPC_LOCAL_BUDGET_MS_R1)
        (void)d_wait(h,(DWORD)(held_until-now));
    /* Timeout, error or signaled: return to HOLD, no retry or status upgrade. */
}
