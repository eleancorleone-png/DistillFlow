/* Linux type-shape check only, not Windows SDK/headers. */
#include <stdint.h>
#include <stddef.h>
typedef int BOOL;
typedef int32_t LONG;
typedef uint32_t DWORD, ULONG;
typedef uint64_t ULONGLONG;
typedef uint8_t BYTE;
typedef void *HANDLE;
typedef struct { DWORD nLength; void *lpSecurityDescriptor; BOOL bInheritHandle; } SECURITY_ATTRIBUTES;
typedef struct { DWORD LowPart; LONG HighPart; } LUID;
typedef struct { DWORD dwLowDateTime,dwHighDateTime; } FILETIME;
typedef struct { uintptr_t Internal,InternalHigh; DWORD Offset, OffsetHigh; HANDLE hEvent; } OVERLAPPED;
#define SECURITY_MAX_SID_SIZE 68
#define TRUE 1
#define FALSE 0
#define HANDLE_FLAG_INHERIT UINT32_C(1)
#define PIPE_NOWAIT UINT32_C(1)
#define PIPE_TYPE_MESSAGE UINT32_C(4)
#define PIPE_SERVER_END UINT32_C(1)
#define PIPE_READMODE_MESSAGE UINT32_C(2)
#define INVALID_HANDLE_VALUE ((HANDLE)(intptr_t)-1)
#define ERROR_IO_PENDING UINT32_C(997)
#define ERROR_MORE_DATA UINT32_C(234)
#define ERROR_BROKEN_PIPE UINT32_C(109)
LONG InterlockedCompareExchange(volatile LONG *, LONG, LONG);
LONG InterlockedExchange(volatile LONG *, LONG);
ULONGLONG GetTickCount64(void);
BOOL GetHandleInformation(HANDLE,DWORD *);
BOOL GetNamedPipeInfo(HANDLE,DWORD *,DWORD *,DWORD *,DWORD *);
BOOL GetNamedPipeHandleStateW(HANDLE,DWORD *,DWORD *,DWORD *,DWORD *,wchar_t *,DWORD);
BOOL GetNamedPipeServerProcessId(HANDLE,ULONG *);
HANDLE CreateEventW(SECURITY_ATTRIBUTES *,BOOL,BOOL,const wchar_t *);
BOOL TransactNamedPipe(HANDLE,void *,DWORD,void *,DWORD,DWORD *,OVERLAPPED *);
BOOL GetOverlappedResultEx(HANDLE,OVERLAPPED *,DWORD *,DWORD,BOOL);
BOOL CancelIoEx(HANDLE,OVERLAPPED *);
DWORD GetLastError(void);
BOOL CloseHandle(HANDLE);

#include <wchar.h>
typedef void *PSID;
typedef struct { PSID Sid; DWORD Attributes; } SID_AND_ATTRIBUTES;
typedef struct { SID_AND_ATTRIBUTES User; } TOKEN_USER;
typedef enum { TokenPrimary=1, TokenImpersonation } TOKEN_TYPE;
typedef enum { TokenUser=1, TokenStatistics=10, TokenSessionId=12 } TOKEN_INFORMATION_CLASS;
typedef struct { LUID TokenId, AuthenticationId; TOKEN_TYPE TokenType; LUID ModifiedId; } TOKEN_STATISTICS;
#define WAIT_TIMEOUT UINT32_C(258)
#define TOKEN_QUERY UINT32_C(8)
#define GENERIC_READ UINT32_C(0x80000000)
#define FILE_WRITE_DATA UINT32_C(2)
#define FILE_WRITE_ATTRIBUTES UINT32_C(0x100)
#define OPEN_EXISTING UINT32_C(3)
#define FILE_FLAG_OVERLAPPED UINT32_C(0x40000000)
#define SECURITY_SQOS_PRESENT UINT32_C(0x100000)
#define SECURITY_IDENTIFICATION UINT32_C(0x10000)
#define PIPE_WAIT UINT32_C(0)
DWORD GetProcessId(HANDLE);
BOOL GetProcessTimes(HANDLE,FILETIME *,FILETIME *,FILETIME *,FILETIME *);
DWORD WaitForSingleObject(HANDLE,DWORD);
BOOL OpenProcessToken(HANDLE,DWORD,HANDLE *);
BOOL GetTokenInformation(HANDLE,TOKEN_INFORMATION_CLASS,void *,DWORD,DWORD *);
BOOL IsValidSid(PSID);
DWORD GetLengthSid(PSID);
HANDLE CreateFileW(const wchar_t*,DWORD,DWORD,SECURITY_ATTRIBUTES*,DWORD,DWORD,HANDLE);
BOOL GetNamedPipeServerSessionId(HANDLE,ULONG *);
BOOL SetNamedPipeHandleState(HANDLE,DWORD *,DWORD *,DWORD *);
BOOL PeekNamedPipe(HANDLE,void *,DWORD,DWORD *,DWORD *,DWORD *);
