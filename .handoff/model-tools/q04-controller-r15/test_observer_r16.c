#ifndef DF_R16_OBSERVER_FIXTURE
#error Test only
#endif
#include "observer_r16.h"
#include <stdio.h>
#include <stdlib.h>
#include <wchar.h>
/* Each suspended child exits 259 after the parent releases its start. No real role,
 * IPC protocol, trust, activation, source or terminal custody is involved. */
static BOOL lend(HANDLE src, DWORD rights, HANDLE *out) {
    return DuplicateHandle(GetCurrentProcess(),src,GetCurrentProcess(),out,rights,FALSE,0);
}
static int drop(HANDLE h) { return !h || CloseHandle(h); }
int wmain(int argc,wchar_t **argv) {
    if (argc==2 && !wcscmp(argv[1],L"idle")) return 259;
    if (argc!=2) return 1;
    const int mode=_wtoi(argv[1]);
    wchar_t self[32768];
    DWORD n=GetModuleFileNameW(NULL,self,32768);
    HANDLE job=NULL;
    PROCESS_INFORMATION pi[3]={0};
    struct df_q04_held_cut_input_r1 h={0};
    struct df_q04_private_cut_r1 out;
    BOOL ok=FALSE;
    size_t i;
    BOOL released[3]={0};
    if (!n || n>=32768 || mode<0 || mode>5) return 2;
    job=CreateJobObjectW(NULL,NULL);
    if (!job || !lend(job,JOB_OBJECT_QUERY,&h.borrowed_job)) goto cleanup;
    memset(h.binding.source,1,32);
    memset(h.binding.attempt,2,32);
    memset(h.binding.manifest,3,32);
    for (i=0;i<3;i++) {
        STARTUPINFOW si={0};
        wchar_t cmd[]=L"observer-test.exe idle";
        FILETIME b,d,k,u;
        si.cb=sizeof si;
        if (!CreateProcessW(self,cmd,NULL,NULL,FALSE,CREATE_SUSPENDED,NULL,NULL,&si,&pi[i]) ||
            (!(mode==1 && i==2) && !AssignProcessToJobObject(job,pi[i].hProcess)) ||
            !lend(pi[i].hProcess,SYNCHRONIZE|PROCESS_QUERY_LIMITED_INFORMATION,
                  &h.process[i].borrowed_process) ||
            !GetProcessTimes(pi[i].hProcess,&b,&d,&k,&u)) goto cleanup;
        h.process[i].expected_pid=pi[i].dwProcessId;
        h.process[i].expected_creation_filetime=df_q04_obs_filetime(b);
    }
    if (mode==2) h.process[2].expected_creation_filetime++;
    if (mode==1 || mode==2 || mode==3) {
        ok=!df_q04_observer_bind_r16(&h,mode==3 ? 0 : GetTickCount64()+30000) &&
           !df_q04_observer_bind_r16(&h,GetTickCount64()+30000) &&
           df_q04_observer_finish_r16(&h,&out)==DF_Q04_CUT_HOLD_INPUT && !out.length;
        goto cleanup;
    }
    if (!df_q04_observer_bind_r16(&h,GetTickCount64()+30000)) goto cleanup;
    if (mode==4) {
        ok=df_q04_observer_finish_r16(&h,&out)==DF_Q04_CUT_HOLD_SAMPLE && !out.length;
    } else {
        for (i=0;i<3;i++) {
            if (ResumeThread(pi[i].hThread)!=(DWORD)1) goto cleanup;
            released[i]=TRUE;
        }
        for (i=0;i<3;i++)
            if (WaitForSingleObject(pi[i].hProcess,10000)!=WAIT_OBJECT_0) goto cleanup;
        if (mode==5) {
            h.binding.source[0]^=1;
            ok=df_q04_observer_finish_r16(&h,&out)==DF_Q04_CUT_HOLD_INPUT && !out.length;
        } else {
            ok=df_q04_observer_finish_r16(&h,&out)==DF_Q04_CUT_HOLD_PRIVATE_BYTES_ONLY &&
               out.sample_status==DF_Q04_OBS_SAMPLE_ONLY && out.length>0 &&
               strstr(out.payload.data,"\"exit_code\":259,")!=NULL &&
               strstr(out.payload.data,"\"signaled\":false")==NULL;
        }
    }
    if (df_q04_observer_finish_r16(&h,&out)!=DF_Q04_CUT_HOLD_INPUT || out.length) ok=FALSE;
cleanup:
    for(i=0;i<3;i++) {
        if (pi[i].hThread && !released[i] && ResumeThread(pi[i].hThread)!=(DWORD)1) ok=FALSE;
        if (pi[i].hProcess && WaitForSingleObject(pi[i].hProcess,10000)!=WAIT_OBJECT_0) ok=FALSE;
        if (!drop(h.process[i].borrowed_process)) ok=FALSE;
        if (!drop(pi[i].hThread)) ok=FALSE;
        if (!drop(pi[i].hProcess)) ok=FALSE;
    }
    if (!drop(h.borrowed_job)) ok=FALSE;
    if (!drop(job)) ok=FALSE;
    if (!ok) return 3;
    puts("R16_OBSERVER_PRIVATE_ONLY");
    return 0;
}
