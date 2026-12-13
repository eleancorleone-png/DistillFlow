/* Linux harness shims only: no Windows ABI or system calls here. */
#include <stdint.h>
#include <stddef.h>
#include <assert.h>
#include <stdio.h>
typedef void *HANDLE;
typedef int BOOL;
typedef uint32_t DWORD;
typedef uint64_t ULONGLONG;
typedef uintptr_t ULONG_PTR;
typedef struct { DWORD dwLowDateTime,dwHighDateTime; } FILETIME;
typedef enum { TokenPrimary=1, TokenImpersonation=2 } TOKEN_TYPE;
enum { TokenType=8, TOKEN_QUERY=8, ERROR_ACCESS_DENIED=5,
       WAIT_OBJECT_0=0, WAIT_TIMEOUT=258 };
#define WAIT_FAILED UINT32_C(0xffffffff)
struct df_dual_owned_r2 {
    HANDLE process;
    HANDLE supervisor_ref;
    DWORD pid;
    FILETIME birth;
};
#define P ((HANDLE)(ULONG_PTR)1)
#define R ((HANDLE)(ULONG_PTR)2)
#define F ((HANDLE)(ULONG_PTR)3)
static struct {
    DWORD waits[2],ticks[3],pid,birth,why;
    int nw,nt,nopen,nquery,ncompare,nclose;
    int times_ok,open_ok,query_ok,match,close_ok;
    HANDLE opened;
    DWORD query_size;
    TOKEN_TYPE token_type;
} g;

static ULONGLONG GetTickCount64(void) {
    assert(g.nt<3); return g.ticks[g.nt++];
}
static DWORD GetLastError(void) {return g.why;}
static DWORD WaitForSingleObject(HANDLE p,DWORD ms) {
    assert(p==P && ms==0 && g.nw<2); return g.waits[g.nw++];
}
static DWORD GetProcessId(HANDLE p) { assert(p==P); return g.pid; }
static BOOL GetProcessTimes(HANDLE p,FILETIME *a,FILETIME *b,FILETIME *c,FILETIME *d) {
    assert(p==P); *a=(FILETIME){g.birth,9}; *b=*c=*d=(FILETIME){0,0};
    return g.times_ok;
}
static BOOL OpenProcessToken(HANDLE p,DWORD mask,HANDLE *out) {
    assert(p==P && mask==TOKEN_QUERY && !g.nopen);
    ++g.nopen; *out=g.opened; return g.open_ok;
}
static BOOL GetTokenInformation(HANDLE h,int cls,void *v,DWORD len,DWORD *got) {
    assert(h==F && cls==TokenType && len==sizeof(TOKEN_TYPE) && !g.nquery);
    ++g.nquery; *(TOKEN_TYPE*)v=g.token_type; *got=g.query_size; return g.query_ok;
}
static BOOL CompareObjectHandles(HANDLE a,HANDLE b) {
    assert(a==F && b==R && !g.ncompare); ++g.ncompare; return g.match;
}
static BOOL CloseHandle(HANDLE h) {
    assert(h==F && !g.nclose); ++g.nclose; return g.close_ok;
}
