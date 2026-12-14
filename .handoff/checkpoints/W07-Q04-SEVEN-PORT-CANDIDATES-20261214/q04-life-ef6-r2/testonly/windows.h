#include <stdint.h>
#include <stddef.h>
#define TRUE 1
#define FALSE 0
#define INVALID_HANDLE_VALUE ((void*)(intptr_t)-1)
#define SECURITY_MAX_SID_SIZE 68
typedef uint64_t ULONGLONG;
typedef uint32_t DWORD;
typedef int32_t LONG;
typedef unsigned char BYTE;
typedef int BOOL;
typedef void *HANDLE;
typedef struct {DWORD LowPart; LONG HighPart;} LUID;
typedef struct {DWORD dwLowDateTime,dwHighDateTime;} FILETIME;
typedef struct {int stub;} OVERLAPPED;
extern DWORD tid;
extern ULONGLONG nowtick;
#define GetCurrentThreadId() tid
#define GetTickCount64() nowtick
static inline LONG InterlockedExchange(volatile LONG*p,LONG n) {LONG old=*p;*p=n;return old;}
static inline LONG InterlockedCompareExchange(volatile LONG*p,LONG n,LONG e){LONG old=*p;if(old==e)*p=n;return old;}
