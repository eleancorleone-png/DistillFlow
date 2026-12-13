#ifndef DF_NC05_IPC_WIRE_R1_H
#define DF_NC05_IPC_WIRE_R1_H

/* Private NC05 candidate wire. Bytes, not a packed struct or strings.
 * Fixed duplex message exchange. No NUL, no extra response field.
 * The five pins locate one attempt; they are NOT bearer credentials.
 */
enum {
    DF_NC05_IPC_MAGIC_SIZE_R1 = 8,
    DF_NC05_IPC_PIN_SIZE_R1 = 32,
    DF_NC05_IPC_RELEASE_OFF_R1 = 8,
    DF_NC05_IPC_ATTEMPT_OFF_R1 = 40,
    DF_NC05_IPC_REGISTRATION_OFF_R1 = 72,
    DF_NC05_IPC_OBSERVER_OFF_R1 = 104,
    DF_NC05_IPC_FIXTURE_OFF_R1 = 136,
    DF_NC05_IPC_REQUEST_SIZE_R1 = 168,
    DF_NC05_IPC_RESPONSE_SIZE_R1 = 8,
    DF_NC05_IPC_LOCAL_BUDGET_MS_R1 = 2000
};
#define DF_NC05_IPC_REQUEST_MARK_R1 "NC05REQ1"
#define DF_NC05_IPC_HOLD_MARK_R1    "NC05HLD1"
#define DF_NC05_IPC_ACK_MARK_R1     "NC05ACK1"
#endif
