"""Synthetic Linux C11 tests; sentinel bytes only. No pipe, Windows or credentials."""
import pathlib
import tempfile
import subprocess
import sys

WIN = """
#include <stdint.h>
#include <stddef.h>
typedef uint8_t BYTE;
typedef uint32_t DWORD;
typedef uint64_t ULONGLONG;
typedef int BOOL;
typedef void *HANDLE;
typedef struct { DWORD low, high; } LUID, FILETIME;
typedef struct { HANDLE hEvent; } OVERLAPPED;
#define SECURITY_MAX_SID_SIZE 68
#define TRUE 1
#define FALSE 0
#define INVALID_HANDLE_VALUE ((HANDLE)(intptr_t)-1)
#define PIPE_SERVER_END 1
#define PIPE_TYPE_MESSAGE 4
#define PIPE_READMODE_MESSAGE 2
#define PIPE_NOWAIT 1
#define ERROR_IO_PENDING 997
ULONGLONG GetTickCount64(void);
BOOL GetNamedPipeInfo(HANDLE,DWORD*,DWORD*,DWORD*,DWORD*);
BOOL GetNamedPipeHandleStateW(HANDLE,DWORD*,DWORD*,DWORD*,DWORD*,void*,DWORD);
BOOL ReadFile(HANDLE,void*,DWORD,DWORD*,OVERLAPPED*);
BOOL WriteFile(HANDLE,const void*,DWORD,DWORD*,OVERLAPPED*);
DWORD GetLastError(void);
BOOL GetOverlappedResultEx(HANDLE,OVERLAPPED*,DWORD*,DWORD,BOOL);
BOOL CancelIoEx(HANDLE,OVERLAPPED*);
"""

MOCK = """
#if defined(_WIN32) || !defined(__linux__) || !defined(NC05_RX_COUNTERS)
#error test-only
#endif
#include "nc05_controller_rx_r1.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static struct df_nc05_rx_r1 s;
static int mode, checks, reads, writes, retires, cancelled, claimed;
static int p, r, w;
static ULONGLONG tick;
static enum df_nc05_rx_disposition_r1 ending;
static const char *reply;
ULONGLONG GetTickCount64(void) { return tick; }

struct df_nc05_rx_r1 *df_nc05_rx_claim_connected_r1(ULONGLONG limit) {
    assert(limit == 2100);
    assert(++claimed == 1);
    if (mode == 1) return NULL;
    s.pipe = &p;
    s.rd.hEvent = &r;
    s.wr.hEvent = mode == 6 ? &r : &w;
    s.deadline = mode == 2 ? 100 : mode == 3 ? 0 : mode == 4 ? 5000 : 125;
    return &s;
}
static void digest(BYTE *out, int v) { memset(out,v,32); }
BOOL df_nc05_rx_read_current_r1(HANDLE h, ULONGLONG limit,
                                struct df_nc05_native_registration_r1 *out) {
    assert(h == &p && limit == (mode == 4 ? 2100 : 125));
    ++checks;
    if (mode == 7 || (mode == 8 && checks == 2)) return FALSE;
    out->abi = 1;
    out->expected.process_id = 42;
    out->expected.sid_size = 4;
    out->expected.sid[0] = 1;
    digest(out->release,1); digest(out->attempt,2);
    digest(out->registration,3); digest(out->prearmed_observer,4);
    digest(out->protected_fixture,5); digest(out->profile,6);
    digest(out->schedule,7); digest(out->host_epoch,8);
    if (mode == 9) out->abi = 0;
    if (mode == 10) out->expected.sid_size = 69;
    if (mode == 11) digest(out->prearmed_observer,0);
    if (mode == 12 && checks == 2) ++out->expected.modified_id.low;
    if (mode == 13 && checks == 2) ++out->host_epoch[0];
    if (mode == 14 && checks == 2) ++out->registration[0];
    if (mode == 15 && checks == 2) tick = limit;
    if (mode == 16) tick = limit;
    return TRUE;
}
void df_nc05_rx_retire_r1(struct df_nc05_rx_r1 *channel,
                          enum df_nc05_rx_disposition_r1 end) {
    assert(channel == &s && ++retires == 1);
    ending = end;
}
BOOL GetNamedPipeInfo(HANDLE h,DWORD *f,DWORD *a,DWORD *b,DWORD *c) {
    assert(h == &p && !a && !b && !c);
    *f = mode == 5 ? 1 : mode == 17 ? 4 : 5;
    return mode != 18;
}
BOOL GetNamedPipeHandleStateW(HANDLE h,DWORD *state,DWORD*a,DWORD*b,DWORD*c,void*d,DWORD e) {
    assert(h == &p && !a && !b && !c && !d && !e);
    *state = mode == 19 ? 0 : mode == 20 ? 3 : 2;
    return mode != 21;
}
BOOL ReadFile(HANDLE h,void *dst,DWORD n,DWORD *count,OVERLAPPED *o) {
    BYTE *data = dst;
    assert(h == &p && o == &s.rd && dst == s.request && n == 168 && !count);
    assert(++reads == 1 && checks == 1);
    memcpy(data,"NC05REQ1",8);
    for (int i=0;i<5;++i) digest(data+8+i*32,i+1);
    if (mode >= 100) ++data[mode-100];
    if (mode == 26) tick = 125;
    return mode != 22 && mode != 23 && mode != 24 && mode != 25 && mode != 26;
}
BOOL WriteFile(HANDLE h,const void *src,DWORD n,DWORD *count,OVERLAPPED *o) {
    assert(h == &p && src == s.reply && n == 8 && !count && o == &s.wr);
    assert(++writes == 1 && checks == 2 && reply && !memcmp(src,reply,8));
    return mode != 28 && mode != 29 && mode != 30;
}
DWORD GetLastError(void) { return mode == 23 ? 234 : mode == 29 ? 109 : ERROR_IO_PENDING; }
BOOL GetOverlappedResultEx(HANDLE h,OVERLAPPED *op,DWORD *got,DWORD ms,BOOL alert) {
    assert(!alert && h == &p && ms == (mode == 4 ? 2000 : 125-tick));
    if (op == &s.rd) {
        if (mode == 24 || mode == 26) return FALSE;
        *got = mode == 25 ? 167 : 168;
        if (mode == 27) tick = 125;
    } else {
        assert(op == &s.wr);
        if (mode == 30) return FALSE;
        *got = mode == 31 ? 7 : 8;
    }
    return TRUE;
}
BOOL CancelIoEx(HANDLE h,OVERLAPPED *op) {
    assert(h == &p && ++cancelled == 1 && op == (mode == 30 ? &s.wr : &s.rd));
    return mode != 26;
}

static int cases;
static void run(int m,int want_reads,const char *want_reply,enum df_nc05_rx_disposition_r1 end) {
    ++cases;
    memset(&s,0,sizeof s);
    mode=m; tick=100; reply=want_reply; ending=DF_RX_RETIRE;
    claimed=checks=reads=writes=retires=cancelled=0;
    df_nc05_controller_receive_once_r1();
    assert(reads == want_reads && writes == !!want_reply && claimed == 1);
    assert(retires == (m != 1) && ending == end && cancelled == (end != DF_RX_RETIRE));
}
int main(void) {
    for(int m=0;m<32;++m) {
        int read = m==0 || m==4 || m==8 || (m>=12 && m<=15) || m>=22;
        int write = m==0 || m==4 || m==22 || m>=28;
        run(m,read,write ? "NC05ACK1" : NULL,
            m==24 || m==26 ? DF_RX_QUARANTINE_READ : m==30 ? DF_RX_QUARANTINE_WRITE : DF_RX_RETIRE);
    }
    for (int i=0;i<168;++i) run(100+i,1,"NC05HLD1",DF_RX_RETIRE);
    printf("synthetic controller receive: %d passed\\n",cases);
    return 0;
}
"""

if __name__ == "__main__":
    if sys.platform != "linux":
        raise SystemExit("Linux synthetic calls only")
    here = pathlib.Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as d:
        root = pathlib.Path(d)
        (root / "windows.h").write_text(WIN)
        (root / "fake.c").write_text(MOCK)
        subprocess.run(["cc", "-std=c11", "-pedantic", "-Wall", "-Wextra", "-Werror",
                        "-O2", "-DNC05_RX_COUNTERS", "-I", d, "-I", str(here),
                        str(here / "nc05_controller_rx_r1.c"), str(root / "fake.c"),
                        "-o", str(root / "test")], check=True, timeout=30)
        subprocess.run([str(root / "test")], check=True, timeout=5)
