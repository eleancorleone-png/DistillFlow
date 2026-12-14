#ifndef MOCK_WINDOWS_H
#define MOCK_WINDOWS_H
#include <stdint.h>
typedef uint8_t BYTE;
typedef uint32_t DWORD;
typedef int32_t BOOL, LONG;
typedef struct { DWORD LowPart; LONG HighPart; } LUID;
typedef struct { DWORD dwLowDateTime, dwHighDateTime; } FILETIME;
#define TRUE 1
#define FALSE 0
#define SECURITY_MAX_SID_SIZE 68
static inline LONG InterlockedCompareExchange(volatile LONG *p,LONG value,LONG old) {
    __atomic_compare_exchange_n(p,&old,value,0,__ATOMIC_SEQ_CST,__ATOMIC_SEQ_CST);
    return old;
}
#endif
