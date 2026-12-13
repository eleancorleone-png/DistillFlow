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
BOOL GetOverlappedResultEx(HANDLE,OVERLAPPED *,DWORD *,DWORD,BOOL);
BOOL CancelIoEx(HANDLE,OVERLAPPED *);
DWORD GetLastError(void);
BOOL CloseHandle(HANDLE);

#include <wchar.h>
typedef void *PSID;
typedef struct { PSID Sid; DWORD Attributes; } SID_AND_ATTRIBUTES;
typedef struct { SID_AND_ATTRIBUTES User; } TOKEN_USER;
typedef enum { TokenPrimary=1, TokenImpersonation } TOKEN_TYPE;
typedef enum { TokenUser=1, TokenGroups=2, TokenStatistics=10, TokenSessionId=12, TokenElevationType=18, TokenElevation=20, TokenIsAppContainer=29 } TOKEN_INFORMATION_CLASS;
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
BOOL GetTokenInformation(HANDLE,TOKEN_INFORMATION_CLASS,void *,DWORD,DWORD *);
BOOL IsValidSid(PSID);
DWORD GetLengthSid(PSID);
HANDLE CreateFileW(const wchar_t*,DWORD,DWORD,SECURITY_ATTRIBUTES*,DWORD,DWORD,HANDLE);
BOOL GetNamedPipeServerSessionId(HANDLE,ULONG *);
BOOL PeekNamedPipe(HANDLE,void *,DWORD,DWORD *,DWORD *,DWORD *);

#define PIPE_READMODE_BYTE UINT32_C(0)
BOOL ReadFile(HANDLE,void *,DWORD,DWORD *,OVERLAPPED *);
BOOL WriteFile(HANDLE,const void *,DWORD,DWORD *,OVERLAPPED *);

typedef struct { DWORD TokenIsElevated; } TOKEN_ELEVATION;
typedef enum { TokenElevationTypeDefault=1, TokenElevationTypeFull, TokenElevationTypeLimited } TOKEN_ELEVATION_TYPE;
typedef struct { DWORD GroupCount; SID_AND_ATTRIBUTES Groups[1]; } TOKEN_GROUPS;
typedef struct { BYTE AclRevision,Sbz; uint16_t AclSize,AceCount,Sbz2; } ACL;
typedef struct { struct { BYTE AceType,AceFlags; uint16_t AceSize; } Header; DWORD Mask,SidStart; } ACCESS_ALLOWED_ACE;
typedef struct { uintptr_t x[5]; } SECURITY_DESCRIPTOR;
#define ACL_REVISION 2
#define SECURITY_DESCRIPTOR_REVISION 1
#define SE_DACL_PROTECTED UINT32_C(0x1000)
#define FILE_GENERIC_READ UINT32_C(0x120089)
#define PIPE_ACCESS_DUPLEX UINT32_C(3)
#define FILE_FLAG_FIRST_PIPE_INSTANCE UINT32_C(0x80000)
#define PIPE_REJECT_REMOTE_CLIENTS UINT32_C(8)
#define ERROR_PIPE_CONNECTED UINT32_C(535)
#define ERROR_NO_TOKEN UINT32_C(1008)
#define WinBuiltinAdministratorsSid 26
HANDLE GetCurrentProcess(void);
HANDLE GetCurrentThread(void);
BOOL OpenProcessToken(HANDLE,DWORD,HANDLE*);
BOOL OpenThreadToken(HANDLE,DWORD,BOOL,HANDLE*);
BOOL GetNamedPipeClientProcessId(HANDLE,ULONG*);
BOOL GetNamedPipeClientSessionId(HANDLE,ULONG*);
BOOL IsWellKnownSid(PSID,int);
BOOL InitializeAcl(ACL*,DWORD,DWORD);
BOOL AddAccessAllowedAce(ACL*,DWORD,DWORD,PSID);
BOOL InitializeSecurityDescriptor(SECURITY_DESCRIPTOR*,DWORD);
BOOL SetSecurityDescriptorOwner(SECURITY_DESCRIPTOR*,PSID,BOOL);
BOOL SetSecurityDescriptorDacl(SECURITY_DESCRIPTOR*,BOOL,ACL*,BOOL);
BOOL SetSecurityDescriptorControl(SECURITY_DESCRIPTOR*,uint16_t,uint16_t);
BOOL IsValidSecurityDescriptor(SECURITY_DESCRIPTOR*);
HANDLE CreateNamedPipeW(const wchar_t*,DWORD,DWORD,DWORD,DWORD,DWORD,DWORD,SECURITY_ATTRIBUTES*);
BOOL ConnectNamedPipe(HANDLE,OVERLAPPED*);

typedef ACL* PACL;
typedef void *PSECURITY_DESCRIPTOR;
typedef uint16_t SECURITY_DESCRIPTOR_CONTROL;
typedef struct { BYTE AceType,AceFlags; uint16_t AceSize; } ACE_HEADER;
#undef READ_CONTROL
#define READ_CONTROL UINT32_C(0x20000)
#define FILE_MAP_READ UINT32_C(4)
#define FILE_MAP_WRITE UINT32_C(2)
#define FILE_MAP_ALL_ACCESS UINT32_C(0xf001f)
#define EVENT_MODIFY_STATE UINT32_C(2)
#define SYNCHRONIZE UINT32_C(0x100000)
#define EVENT_ALL_ACCESS UINT32_C(0x1f0003)
#define PAGE_READWRITE UINT32_C(4)
#define SE_KERNEL_OBJECT 6
#define OWNER_SECURITY_INFORMATION UINT32_C(1)
#define DACL_SECURITY_INFORMATION UINT32_C(4)
#define ERROR_SUCCESS UINT32_C(0)
#define ERROR_ALREADY_EXISTS UINT32_C(183)
#define ACCESS_ALLOWED_ACE_TYPE 0
#define WAIT_OBJECT_0 UINT32_C(0)
BOOL ConvertStringSidToSidW(const wchar_t *,PSID *);
BYTE *GetSidSubAuthorityCount(PSID);
DWORD *GetSidSubAuthority(PSID,DWORD);
void *LocalFree(void *);
DWORD GetSecurityInfo(HANDLE,int,DWORD,PSID *,PSID *,PACL *,PACL *,PSECURITY_DESCRIPTOR *);
BOOL EqualSid(PSID,PSID);
BOOL GetSecurityDescriptorControl(PSECURITY_DESCRIPTOR,SECURITY_DESCRIPTOR_CONTROL *,DWORD *);
BOOL IsValidAcl(PACL);
BOOL GetAce(PACL,DWORD,void **);
HANDLE OpenFileMappingW(DWORD,BOOL,const wchar_t *);
void *MapViewOfFile(HANDLE,DWORD,DWORD,DWORD,size_t);
BOOL UnmapViewOfFile(const void *);
HANDLE OpenEventW(DWORD,BOOL,const wchar_t *);
BOOL SetEvent(HANDLE);
void SetLastError(DWORD);
HANDLE CreateFileMappingW(HANDLE,SECURITY_ATTRIBUTES *,DWORD,DWORD,DWORD,const wchar_t *);
void MemoryBarrier(void);

BOOL ProcessIdToSessionId(DWORD,DWORD*);
