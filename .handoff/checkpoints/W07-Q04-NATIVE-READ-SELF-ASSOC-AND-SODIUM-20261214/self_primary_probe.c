#include "nc05_dual_primary_assoc_r1.h"
#include <stdio.h>

int main(void) {
    struct df_dual_owned_r2 own = {0};
    HANDLE process = NULL, primary = NULL;
    HANDLE pseudo = GetCurrentProcess();
    FILETIME exit_time, kernel_time, user_time;
    DWORD why = 0;
    int code = 10;
    ULONGLONG tick = GetTickCount64();
    if (tick == 0 || !DuplicateHandle(pseudo, pseudo, pseudo, &process,
                                     SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION,
                                     FALSE, 0)) goto done;
    if (!OpenProcessToken(process,TOKEN_QUERY,&primary)) goto done;
    own.process = process;
    own.pid = GetCurrentProcessId();
    if (!GetProcessTimes(process,&own.birth,&exit_time,&kernel_time,&user_time)) goto done;
    if (df_dual_compare_current_primary_r1(&own,primary,tick+10000,&why) != DF_DUAL_ASSOC_MATCH_R1) { code = 11; goto done; }
    if (df_dual_compare_current_primary_r1(&own,primary,tick,&why) != DF_DUAL_ASSOC_DEADLINE_R1) { code = 12; goto done; }
    own.birth.dwLowDateTime ^= 1u;
    if (df_dual_compare_current_primary_r1(&own,primary,tick+10000,&why) != DF_DUAL_ASSOC_PROCESS_PIN_R1) { code = 13; goto done; }
    code = 0;
done:
    if (primary && !CloseHandle(primary)) code = 14;
    if (process && !CloseHandle(process)) code = 14;
    if (code == 0) puts("PASS self-primary match, expired deadline, wrong creation pin. No pipe or peer.");
    else printf("FAIL status=%d\n",code);
    return code;
}
