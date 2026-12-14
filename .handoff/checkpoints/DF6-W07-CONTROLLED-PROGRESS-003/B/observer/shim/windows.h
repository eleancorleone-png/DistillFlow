/* Linux compile check only: intentionally incomplete, NOT an SDK or ABI.
 * No function bodies, callback stubs or actual OS bindings. */
#ifndef DF_Q04_COMPILE_ONLY_DECLS_H
#define DF_Q04_COMPILE_ONLY_DECLS_H
#if defined(_WIN32) || !defined(DF_Q04_LINUX_DECLS_ONLY)
#error Do not use the declaration shim in a Windows or non-review build.
#endif
#include <stdint.h>
typedef void *HANDLE;
typedef int32_t BOOL;
typedef uint32_t DWORD;
typedef struct { DWORD dwLowDateTime, dwHighDateTime; } FILETIME;
typedef struct {
    DWORD TotalProcesses, ActiveProcesses, TotalTerminatedProcesses;
} JOBOBJECT_BASIC_ACCOUNTING_INFORMATION;
typedef enum { JobObjectBasicAccountingInformation = 1 } JOBOBJECTINFOCLASS;
#define INVALID_HANDLE_VALUE ((HANDLE)(intptr_t)-1)
#define TRUE 1
#define WAIT_OBJECT_0 0u
#define WAIT_TIMEOUT 258u
extern BOOL QueryInformationJobObject(HANDLE, JOBOBJECTINFOCLASS, void *, DWORD, DWORD *);
extern DWORD GetProcessId(HANDLE);
extern DWORD WaitForSingleObject(HANDLE, DWORD);
extern BOOL GetProcessTimes(HANDLE, FILETIME *, FILETIME *, FILETIME *, FILETIME *);
extern BOOL GetExitCodeProcess(HANDLE, DWORD *);
#endif
