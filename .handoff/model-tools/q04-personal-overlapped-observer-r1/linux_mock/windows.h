#ifndef DF_Q04_OVL_MOCK_WINDOWS_H
#define DF_Q04_OVL_MOCK_WINDOWS_H
#include <stddef.h>
#include <stdint.h>
typedef uint8_t BYTE;
typedef uint32_t DWORD;
typedef uint64_t ULONGLONG;
typedef uintptr_t ULONG_PTR;
typedef int BOOL;
typedef void *HANDLE;
typedef struct { ULONG_PTR Internal,InternalHigh; DWORD Offset,OffsetHigh; HANDLE hEvent; } OVERLAPPED;
#define FALSE 0
#define TRUE 1
#define INFINITE UINT32_C(0xffffffff)
#define WAIT_TIMEOUT UINT32_C(258)
#define ERROR_IO_PENDING UINT32_C(997)
#define ERROR_IO_INCOMPLETE UINT32_C(996)
#define ERROR_OPERATION_ABORTED UINT32_C(995)
#define ERROR_BROKEN_PIPE UINT32_C(109)
#define ERROR_ACCESS_DENIED UINT32_C(5)
#define ERROR_NOT_FOUND UINT32_C(1168)
#define ERROR_PIPE_NOT_CONNECTED UINT32_C(233)
ULONGLONG GetTickCount64(void);
DWORD GetLastError(void);
BOOL ReadFile(HANDLE,void *,DWORD,DWORD *,OVERLAPPED *);
BOOL GetOverlappedResult(HANDLE,OVERLAPPED *,DWORD *,BOOL);
BOOL GetOverlappedResultEx(HANDLE,OVERLAPPED *,DWORD *,DWORD,BOOL);
BOOL CancelIoEx(HANDLE,OVERLAPPED *);
void *SecureZeroMemory(void *,size_t);
#endif
