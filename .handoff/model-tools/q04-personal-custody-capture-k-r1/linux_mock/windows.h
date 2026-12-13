#ifndef DF_Q04_K_WINDOWS_MOCK_H
#define DF_Q04_K_WINDOWS_MOCK_H
#include <stddef.h>
#include <stdint.h>
typedef uint8_t BYTE;
typedef uint32_t DWORD;
typedef uint64_t ULONGLONG;
typedef uintptr_t ULONG_PTR;
typedef int BOOL;
typedef void *HANDLE;
typedef struct { DWORD dwLowDateTime,dwHighDateTime; } FILETIME;
typedef struct { DWORD ActiveProcesses,TotalProcesses,TotalTerminatedProcesses; } JOBOBJECT_BASIC_ACCOUNTING_INFORMATION;
#define TRUE 1
#define FALSE 0
#define INVALID_HANDLE_VALUE ((HANDLE)(intptr_t)-1)
#define JobObjectBasicAccountingInformation 1
#define WAIT_OBJECT_0 UINT32_C(0)
#define WAIT_TIMEOUT UINT32_C(258)
#define WAIT_FAILED UINT32_C(0xffffffff)
DWORD GetProcessId(HANDLE);
DWORD WaitForSingleObject(HANDLE,DWORD);
BOOL GetProcessTimes(HANDLE,FILETIME *,FILETIME *,FILETIME *,FILETIME *);
BOOL GetExitCodeProcess(HANDLE,DWORD *);
BOOL QueryInformationJobObject(HANDLE,int,void *,DWORD,DWORD *);
ULONGLONG GetTickCount64(void);
void *SecureZeroMemory(void *,size_t);
#endif
