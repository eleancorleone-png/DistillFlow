#include "nc05_dual_primary_assoc_r1.h"
#include <handleapi.h>

static BOOL ordinary_handle(HANDLE h) {
    ULONG_PTR n=(ULONG_PTR)h;
    return n != 0 && n < (ULONG_PTR)-16;
}

static enum df_dual_assoc_status_r1 live_pin(
    const struct df_dual_owned_r2 *owned,DWORD *why) {
    FILETIME birth, exit, kernel, user;
    DWORD pid,w=WaitForSingleObject(owned->process,0);
    if(w==WAIT_OBJECT_0) return DF_DUAL_ASSOC_PROCESS_EXITED_R1;
    if(w!=WAIT_TIMEOUT) {
        if(w==WAIT_FAILED) *why=GetLastError();
        return DF_DUAL_ASSOC_PROCESS_UNAVAILABLE_R1;
    }
    pid=GetProcessId(owned->process);
    if(!pid) {
        *why=GetLastError();
        return DF_DUAL_ASSOC_PROCESS_UNAVAILABLE_R1;
    }
    if(pid!=owned->pid) return DF_DUAL_ASSOC_PROCESS_PIN_R1;
    if(!GetProcessTimes(owned->process,&birth,&exit,&kernel,&user)) {
        *why=GetLastError();
        return DF_DUAL_ASSOC_PROCESS_UNAVAILABLE_R1;
    }
    if(birth.dwLowDateTime!=owned->birth.dwLowDateTime ||
       birth.dwHighDateTime!=owned->birth.dwHighDateTime)
        return DF_DUAL_ASSOC_PROCESS_PIN_R1;
    return DF_DUAL_ASSOC_MATCH_R1;
}

enum df_dual_assoc_status_r1 df_dual_compare_current_primary_r1(
    const struct df_dual_owned_r2 *owned,HANDLE retained,
    ULONGLONG deadline,DWORD *win32_error) {
    HANDLE fresh=NULL;
    TOKEN_TYPE type=0;
    DWORD got=0,why=0;
    enum df_dual_assoc_status_r1 result=DF_DUAL_ASSOC_BAD_INPUT_R1;
    if(win32_error) *win32_error=0;
    if(!owned || !ordinary_handle(owned->process) || !ordinary_handle(retained) ||
       owned->process==retained || !owned->pid ||
       (!owned->birth.dwLowDateTime && !owned->birth.dwHighDateTime) || !deadline)
        return result;
    if(GetTickCount64()>=deadline) return DF_DUAL_ASSOC_DEADLINE_R1;
    result=live_pin(owned,&why);
    if(result!=DF_DUAL_ASSOC_MATCH_R1) goto done;
    if(GetTickCount64()>=deadline) return DF_DUAL_ASSOC_DEADLINE_R1;
    if(!OpenProcessToken(owned->process,TOKEN_QUERY,&fresh)) {
        why=GetLastError();
        result=why==ERROR_ACCESS_DENIED ? DF_DUAL_ASSOC_OPEN_DENIED_R1 :
            DF_DUAL_ASSOC_OPEN_UNAVAILABLE_R1;
        goto done;
    }
    /* Invalid or aliased outputs cannot be closed as owned local handles. */
    if(!ordinary_handle(fresh) || fresh==retained || fresh==owned->process) {
        result=DF_DUAL_ASSOC_TOKEN_UNAVAILABLE_R1;
        goto done;
    }
    if(!GetTokenInformation(fresh,TokenType,&type,(DWORD)sizeof(type),&got)) {
        why=GetLastError();
        result=DF_DUAL_ASSOC_TOKEN_UNAVAILABLE_R1;
    } else if(got!=(DWORD)sizeof(type)) {
        result=DF_DUAL_ASSOC_TOKEN_UNAVAILABLE_R1;
    } else if(type!=TokenPrimary) {
        result=DF_DUAL_ASSOC_NOT_PRIMARY_R1;
    } else if(!CompareObjectHandles(fresh,retained)) {
        /* False may also be failure; never claim observed distinct objects. */
        result=DF_DUAL_ASSOC_NO_OBJECT_MATCH_R1;
    } else {
        result=live_pin(owned,&why);
    }
    if(!CloseHandle(fresh)) {
        why=GetLastError();
        result=DF_DUAL_ASSOC_CLOSE_UNKNOWN_R1;
    }
    if(result==DF_DUAL_ASSOC_MATCH_R1 && GetTickCount64()>=deadline)
        result=DF_DUAL_ASSOC_DEADLINE_R1;
done:
    if(win32_error) *win32_error=why;
    return result;
}
