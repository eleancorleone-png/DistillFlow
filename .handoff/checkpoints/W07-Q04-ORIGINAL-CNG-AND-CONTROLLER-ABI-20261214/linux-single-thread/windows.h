/* Linux-only stand-in for seven offline single-thread scenarios. */
#ifndef DF_NC05_OFFLINE_SYNTHETIC_READ_PROVIDER_TEST_R1
#error Cannot use in a real build
#endif
#ifdef _WIN32
#error Linux fixture only
#endif
#include <stdint.h>
typedef uint32_t DWORD;
typedef uint8_t BYTE;
typedef int32_t LONG;
typedef int BOOL;
typedef void *HANDLE;
typedef struct {DWORD LowPart; LONG HighPart;} LUID;
typedef struct {DWORD dwLowDateTime,dwHighDateTime;} FILETIME;
typedef struct {uint64_t VolumeSerialNumber;struct { BYTE Identifier[16]; } FileId;} FILE_ID_INFO;
#define TRUE 1
#define FALSE 0
#define SECURITY_MAX_SID_SIZE 68
#define INVALID_HANDLE_VALUE ((HANDLE)(intptr_t)-1)
static inline LONG InterlockedCompareExchange(volatile LONG *p,LONG n,LONG c){
    LONG old=*p;
    if (old==c) *p=n;
    return old;
}
