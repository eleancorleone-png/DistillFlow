#ifndef DF_Q04_K_CAPTURE_ONE_R1_H
#define DF_Q04_K_CAPTURE_ONE_R1_H
#include "nc05_terminal_observer_r1.h"

enum { DF_Q04_K_FRAME_R1=33, DF_Q04_K_LIMIT_R1=34 };
struct df_q04_k_capture_pin_r1 {
    struct df_q04_obs_process_pin process;
    HANDLE borrowed_stdout_read;
    BYTE scope_sha256[32]; /* protected attempt/role/image/stream provenance */
    BYTE expected_sha256[32]; /* pinned before launch; never inferred from stdout */
    ULONGLONG exclusive_deadline;
};
struct df_q04_k_private_sample_r1 {
    BYTE original[DF_Q04_K_FRAME_R1];
    BYTE sha256[32];
    struct df_q04_obs_process_sample terminal;
};
enum df_q04_k_result_r1 {
    DF_Q04_K_HOLD_R1=0, DF_Q04_K_MEMORY_SAMPLE_ONLY_R1,
    DF_Q04_K_BAD_INPUT_R1, DF_Q04_K_DEADLINE_R1,
    DF_Q04_K_SOURCE_UNBOUND_R1, DF_Q04_K_TERMINAL_UNKNOWN_R1,
    DF_Q04_K_EXIT_NOT_ZERO_R1, DF_Q04_K_ONCE_NOT_AUTHORIZED_R1,
    DF_Q04_K_BOUND_UNAVAILABLE_R1, DF_Q04_K_READ_UNKNOWN_R1,
    DF_Q04_K_SHORT_R1, DF_Q04_K_EXTRA_R1,
    DF_Q04_K_FRAME_INVALID_R1, DF_Q04_K_DIGEST_UNVERIFIED_R1
};
enum df_q04_k_source_cut_r1 { DF_Q04_K_ENTRY_R1=1, DF_Q04_K_AFTER_R1 };
enum df_q04_k_once_r1 { DF_Q04_K_ONCE_HOLD_R1=0,
    DF_Q04_K_ONCE_BOUNDED_SPENT_R1, DF_Q04_K_ONCE_NO_BOUND_R1 };
enum df_q04_k_read_r1 { DF_Q04_K_IO_UNKNOWN_R1=0,
    DF_Q04_K_IO_RAW_EOF_R1, DF_Q04_K_IO_SHORT_R1, DF_Q04_K_IO_EXTRA_R1,
    DF_Q04_K_IO_NOT_BOUNDED_R1 };

/* Required external native ports. NONE has a fallback or implementation here.
 * Only an actually authorized protected observer may supply these contracts.
 * ENTRY/AFTER authenticate original custody, same exact held objects,
 * current same-attempt role/image/lease and fixed preregistered SHA.
 * AFTER verifies current provenance of the completed successful read.
 * The read port, not AFTER, preserves permitted actual failure evidence.
 * Never accept self-assertions.
 */
BOOL df_q04_k_verify_capture_origin_r1(const struct df_q04_k_capture_pin_r1 *,
    enum df_q04_k_source_cut_r1);
/* Atomically claim one protected read for this exact scope. Prove all kernel
 * writer copies closed and no pending/concurrent reader, exclusive dedicated
 * read-only stream, private originals route and genuinely deadline-safe read
 * provider. No timing-only check or writer-close inference from process exit.
 * Ambiguity means HOLD; no claim may be reacquired/retried after uncertainty. */
enum df_q04_k_once_r1 df_q04_k_claim_capture_once_r1(
    const struct df_q04_k_capture_pin_r1 *,const struct df_q04_obs_process_sample *);
/* One bounded exact-stream transaction: cap is fixed 34 and separate EOF
 * check must be truly reified against THIS still-held reader. No drain loop,
 * switching handles, fresh source, or synthetic EOF accepted. Return
 * RAW_EOF only with real EOF and its exact raw-byte count. Do not issue an I/O
 * whose waiting bound cannot be guaranteed (including arbitrary synchronous
 * ReadFile/Peek). Preserve authorized failed original output in private port.
 */
enum df_q04_k_read_r1 df_q04_k_read_raw_eof_once_r1(
    const struct df_q04_k_capture_pin_r1 *,BYTE *,DWORD,DWORD *);

/* Borrow only; authenticated holder preserves handles/input until return, no
 * reuse/reassignment or alias with output. Only private in-memory sample,
 * never authorizes K, seals/writes a file, or accepts a receipt/Go. */
enum df_q04_k_result_r1 df_q04_k_capture_one_receipt_r1(
    const struct df_q04_k_capture_pin_r1 *,struct df_q04_k_private_sample_r1 *);
#endif
