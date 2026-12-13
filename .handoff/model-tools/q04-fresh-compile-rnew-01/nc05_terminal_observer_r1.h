#ifndef DF_W07_Q04_NC05_TERMINAL_OBSERVER_R1_H
#define DF_W07_Q04_NC05_TERMINAL_OBSERVER_R1_H

#include <windows.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

/*
 * Personal NC05: one read-only sample of the three already admitted processes
 * and their already retained Job. No launcher, service calls, allocation or
 * handle ownership transfer. Inputs must come from the trusted in-process
 * observer carrier, never from a serialized PID, HANDLE or user argument.
 * The carrier keeps all handles open and inputs stable until return; output
 * must not overlap inputs. Process rights needed: SYNCHRONIZE and
 * PROCESS_QUERY_LIMITED_INFORMATION; Job rights needed: JOB_OBJECT_QUERY.
 * Do not request broader rights. The carrier independently verifies role,
 * original binding, ancestry, membership, deadlines, release and custody.
 * This sample by itself is not atomic, a signed receipt, or acceptance.
 * Two equal Job cuts detect some changes but cannot prove continuity.
 *
 * Read-only API patterns adapted from observe_c1a.c (O1b) and F1b / J1.
 * https://learn.microsoft.com/windows/win32/api/processthreadsapi/nf-processthreadsapi-getprocesstimes
 * https://learn.microsoft.com/windows/win32/api/processthreadsapi/nf-processthreadsapi-getexitcodeprocess
 * https://learn.microsoft.com/windows/win32/api/jobapi2/nf-jobapi2-queryinformationjobobject
 */

enum { DF_Q04_NC05_TERMINAL_ROWS = 3 };

enum df_q04_obs_status {
    DF_Q04_OBS_SAMPLE_ONLY = 0,
    DF_Q04_OBS_HOLD_INPUT,
    DF_Q04_OBS_HOLD_PROCESS_QUERY,
    DF_Q04_OBS_HOLD_PROCESS_IDENTITY,
    DF_Q04_OBS_HOLD_JOB_QUERY,
    DF_Q04_OBS_HOLD_SAMPLE_CHANGED
};

struct df_q04_obs_process_pin {
    HANDLE borrowed_process;
    DWORD expected_pid;
    uint64_t expected_creation_filetime;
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

static inline uint64_t
df_q04_obs_filetime(FILETIME ft)
{
    return ((uint64_t)ft.dwHighDateTime << 32) | (uint64_t)ft.dwLowDateTime;
}

static inline BOOL
df_q04_obs_job_accounting(HANDLE job, JOBOBJECT_BASIC_ACCOUNTING_INFORMATION *value)
{
    DWORD bytes = 0;
    return QueryInformationJobObject(job, JobObjectBasicAccountingInformation,
              value, (DWORD)sizeof(*value), &bytes) &&
           bytes == (DWORD)sizeof(*value) &&
           value->ActiveProcesses <= value->TotalProcesses &&
           value->TotalTerminatedProcesses <= value->TotalProcesses;
}

static inline enum df_q04_obs_status
df_q04_nc05_observe_terminal_cut(
    HANDLE borrowed_job,
    const struct df_q04_obs_process_pin *pinned,
    size_t count,
    struct df_q04_obs_terminal_cut *out)
{
    JOBOBJECT_BASIC_ACCOUNTING_INFORMATION before, after;
    struct df_q04_obs_terminal_cut sample;
    size_t i, j;

    if (out == NULL) return DF_Q04_OBS_HOLD_INPUT;
    memset(out, 0, sizeof(*out));
    memset(&sample, 0, sizeof(sample));
    if (borrowed_job == NULL || borrowed_job == INVALID_HANDLE_VALUE ||
        pinned == NULL || count != DF_Q04_NC05_TERMINAL_ROWS)
        return DF_Q04_OBS_HOLD_INPUT;

    for (i = 0; i < count; ++i) {
        if (pinned[i].borrowed_process == NULL ||
            pinned[i].borrowed_process == INVALID_HANDLE_VALUE ||
            pinned[i].expected_pid == 0 || pinned[i].expected_creation_filetime == 0)
            return DF_Q04_OBS_HOLD_INPUT;
        for (j = 0; j < i; ++j) {
            if (pinned[i].borrowed_process == pinned[j].borrowed_process ||
                pinned[i].expected_pid == pinned[j].expected_pid)
                return DF_Q04_OBS_HOLD_PROCESS_IDENTITY;
        }
    }
    if (!df_q04_obs_job_accounting(borrowed_job, &before))
        return DF_Q04_OBS_HOLD_JOB_QUERY;

    for (i = 0; i < count; ++i) {
        struct df_q04_obs_process_sample *row = &sample.rows[i];
        HANDLE process = pinned[i].borrowed_process;
        FILETIME creation, exit, kernel, user;
        DWORD waited;

        row->pid = GetProcessId(process);
        if (row->pid == 0)
            return DF_Q04_OBS_HOLD_PROCESS_QUERY;
        if (row->pid != pinned[i].expected_pid)
            return DF_Q04_OBS_HOLD_PROCESS_IDENTITY;

        waited = WaitForSingleObject(process, 0);
        if (waited != WAIT_OBJECT_0 && waited != WAIT_TIMEOUT)
            return DF_Q04_OBS_HOLD_PROCESS_QUERY;
        if (!GetProcessTimes(process, &creation, &exit, &kernel, &user))
            return DF_Q04_OBS_HOLD_PROCESS_QUERY;
        row->creation_filetime = df_q04_obs_filetime(creation);
        if (row->creation_filetime != pinned[i].expected_creation_filetime)
            return DF_Q04_OBS_HOLD_PROCESS_IDENTITY;

        if (waited == WAIT_OBJECT_0) {
            row->signaled = TRUE;
            row->exit_filetime = df_q04_obs_filetime(exit);
            /* The handle signal, not exit code 259, determines exit state. */
            if (row->exit_filetime == 0 || !GetExitCodeProcess(process, &row->exit_code))
                return DF_Q04_OBS_HOLD_PROCESS_QUERY;
        } else {
            const DWORD again = WaitForSingleObject(process, 0);
            if (again == WAIT_OBJECT_0)
                return DF_Q04_OBS_HOLD_SAMPLE_CHANGED;
            if (again != WAIT_TIMEOUT)
                return DF_Q04_OBS_HOLD_PROCESS_QUERY;
        }
    }

    if (!df_q04_obs_job_accounting(borrowed_job, &after))
        return DF_Q04_OBS_HOLD_JOB_QUERY;
    if (before.ActiveProcesses != after.ActiveProcesses ||
        before.TotalProcesses != after.TotalProcesses ||
        before.TotalTerminatedProcesses != after.TotalTerminatedProcesses)
        return DF_Q04_OBS_HOLD_SAMPLE_CHANGED;
    sample.job_active = after.ActiveProcesses;
    sample.job_total = after.TotalProcesses;
    sample.job_limit_terminated = after.TotalTerminatedProcesses;
    *out = sample;
    return DF_Q04_OBS_SAMPLE_ONLY;
}
#endif
