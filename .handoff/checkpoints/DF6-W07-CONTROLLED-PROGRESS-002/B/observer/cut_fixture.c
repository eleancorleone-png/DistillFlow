/* Harness only. Exact value declarations from 658c7853. No HANDLE or Windows API. */
#include <stdint.h>
typedef uint32_t DWORD;
typedef int32_t BOOL;
enum { DF_Q04_NC05_TERMINAL_ROWS = 3 };

enum df_q04_obs_status {
    DF_Q04_OBS_SAMPLE_ONLY = 0,
    DF_Q04_OBS_HOLD_INPUT,
    DF_Q04_OBS_HOLD_PROCESS_QUERY,
    DF_Q04_OBS_HOLD_PROCESS_IDENTITY,
    DF_Q04_OBS_HOLD_JOB_QUERY,
    DF_Q04_OBS_HOLD_SAMPLE_CHANGED
};

struct df_q04_obs_process_sample {
    DWORD pid;
    uint64_t creation_filetime;
    BOOL signaled;
    uint64_t exit_filetime; /* Meaningful only if signaled. */
    DWORD exit_code;       /* Meaningful only if signaled. */
};

struct df_q04_obs_terminal_cut {
    struct df_q04_obs_process_sample rows[DF_Q04_NC05_TERMINAL_ROWS];
    DWORD job_active;
    DWORD job_total;
    DWORD job_limit_terminated; /* Not a count of ordinary exits. */
};

#include "q04_cut_bytes_r1.h"

size_t test_encode(enum df_q04_obs_status s, const struct df_q04_obs_terminal_cut *cut,
                   const struct q04_cut_pins *pins, struct q04_cut_bytes *out)
{
    return q04_cut_encode_r1(s, cut, pins, out);
}
