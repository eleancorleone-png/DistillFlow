#ifndef DF_Q04_OVERLAPPED_EOF_R1_H
#define DF_Q04_OVERLAPPED_EOF_R1_H
#include <windows.h>

enum { DF_Q04_OVL_CAP_R1=34, DF_Q04_OVL_FRAME_R1=33 };
enum df_q04_ovl_state_r1 {
    DF_Q04_OVL_UNUSED_R1=0, DF_Q04_OVL_SPENT_R1, DF_Q04_OVL_KERNEL_PENDING_R1
};
enum df_q04_ovl_result_r1 {
    DF_Q04_OVL_HOLD_R1=0, DF_Q04_OVL_FRAME_RAW_EOF_R1, DF_Q04_OVL_SHORT_R1,
    DF_Q04_OVL_EXTRA_R1, DF_Q04_OVL_UNBOUND_R1, DF_Q04_OVL_DEADLINE_R1,
    DF_Q04_OVL_UNKNOWN_R1, DF_Q04_OVL_PENDING_HOLD_R1
};
struct df_q04_ovl_pin_r1 {
    HANDLE reader; /* already supplied direct FILE_FLAG_OVERLAPPED byte reader */
    HANDLE event;  /* private manual-reset event used only for this context */
    ULONGLONG exclusive_deadline; /* GetTickCount64; no INFINITE wait */
    BYTE scope_sha256[32]; /* authenticated attempt/transport/role/holder */
};
/* Holder-allocated retained private storage, initialized once to all zeroes.
 * Must stay at the same address, serialized, and not be caller-stack memory.
 * No releases, recycling, or raw/OVERLAPPED access or writes by caller while
 * KERNEL_PENDING. Holder keeps BOTH exact borrowed handles open and stable.
 * This struct is process-local and nonportable; never serialize as authority. */
struct df_q04_ovl_context_r1 {
    enum df_q04_ovl_state_r1 state;
    HANDLE reader,event;
    ULONGLONG deadline;
    OVERLAPPED request;
    BYTE raw[DF_Q04_OVL_CAP_R1];
    BOOL cancel_requested;
};
struct df_q04_ovl_raw_r1 { BYTE bytes[DF_Q04_OVL_FRAME_R1]; };

/* Unresolved protected port. Atomically consume approval for this exact
 * existing local byte-pipe instance and distinct stable event/context.
 * Authenticate creation/open flags (not object names or integer handles),
 * all-writer closure and single-reader scope; certify the approved local
 * transport, bounded submission/wait regime and pending-retention capacity.
 * Event-only completion: no IO completion port, callbacks or other consumers
 * may retain the request address after a confirmed event-based completion.
 * No fallback for a synchronous anonymous pipe or missing deployment facts. */
BOOL df_q04_ovl_claim_existing_transport_r1(const struct df_q04_ovl_pin_r1 *,
    const struct df_q04_ovl_context_r1 *);
/* out is meaningful only for FRAME_RAW_EOF. Pending re-entry does NOT
 * clear out. Authorized caller zeroizes its separate private output after
 * preserved private custody or rejection; not during kernel ownership. */
enum df_q04_ovl_result_r1 df_q04_capture_overlapped_eof_once_r1(
    struct df_q04_ovl_context_r1 *,const struct df_q04_ovl_pin_r1 *,
    struct df_q04_ovl_raw_r1 *);
/* Check only completion/cancel retirement (zero wait), never a second read,
 * re-cancel, or acceptance. TRUE means no remaining kernel reference from
 * this adapter; does not close borrowed objects or preserve external data. */
BOOL df_q04_ovl_try_reap_r1(struct df_q04_ovl_context_r1 *);
/* Serialized authorized holder-only cleanup after private capture disposition
 * and confirmed nonpending SPENT state. Zeroizes only raw/request, does not
 * clear the one-shot state or close borrowed handles. Pending/unused refuse. */
BOOL df_q04_ovl_retire_private_r1(struct df_q04_ovl_context_r1 *);
#endif
