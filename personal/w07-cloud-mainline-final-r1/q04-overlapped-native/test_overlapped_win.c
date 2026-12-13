/* Hosted-test only. Links the exact archived PR44 adapter unchanged. */
#include "q04_overlapped_eof_r1.h"
#include <bcrypt.h>
#include <sddl.h>
#include <stdio.h>
#include <string.h>
#include <wchar.h>
#define CHECK(x) do { if (!(x)) { \
    fprintf(stderr,"q04_fixture_fail line=%u win32=%lu\n", \
        (unsigned)__LINE__,(unsigned long)GetLastError()); return 0; \
    } } while(0)
struct fixture {
    struct df_q04_ovl_context_r1 *ctx;
    struct df_q04_ovl_pin_r1 pin;
    OVERLAPPED connect;
    HANDLE writer;
    BOOL enabled, allow_open_writer_for_timeout, consumed;
};
static struct fixture *active;
BOOL df_q04_ovl_claim_existing_transport_r1(const struct df_q04_ovl_pin_r1 *pin,
    const struct df_q04_ovl_context_r1 *ctx) {
    DWORD flags=0, instances=0;
    struct fixture *f=active;
    /* Fixture-only link adapter, not the live K port. */
    if(!f || !f->enabled || f->consumed || pin!=&f->pin || ctx!=f->ctx ||
       ctx->state!=DF_Q04_OVL_SPENT_R1 ||
       (!f->allow_open_writer_for_timeout && f->writer)) return FALSE;
    SetLastError(0);
    {
        const BOOL info=GetNamedPipeInfo(pin->reader,&flags,NULL,NULL,&instances);
        const DWORD error=info?0:GetLastError();
        printf("Q04_PIPE_INFO info=%u flags=%lu max_instances=%lu error=%lu\n",
            (unsigned)info,(unsigned long)flags,(unsigned long)instances,(unsigned long)error);
        /* The hosted byte pipe reported the explicitly requested
         * reject-remote mode bit along with server-end. Preserve the exact
         * known mask; message mode or any unexpected bit is still rejected. */
        if(!info || (flags!=PIPE_SERVER_END &&
                     flags!=(PIPE_SERVER_END|PIPE_REJECT_REMOTE_CLIENTS)) ||
           instances!=1) return FALSE;
    }
    f->consumed=TRUE;
    return TRUE;
}
static BOOL entropy(BYTE *p,ULONG count) {
    return BCryptGenRandom(NULL,p,count,BCRYPT_USE_SYSTEM_PREFERRED_RNG)==0;
}
static BOOL dacl(PSECURITY_DESCRIPTOR *out) {
    HANDLE token=NULL;
    union { TOKEN_USER align; BYTE bytes[256]; } data;
    DWORD used=0;
    LPWSTR sid=NULL;
    WCHAR text[320];
    BOOL ok=FALSE;
    if(!OpenProcessToken(GetCurrentProcess(),TOKEN_QUERY,&token)) return FALSE;
    if(GetTokenInformation(token,TokenUser,data.bytes,(DWORD)sizeof(data),&used) &&
       used>=sizeof(TOKEN_USER) && ConvertSidToStringSidW(data.align.User.Sid,&sid) &&
       swprintf_s(text,_countof(text),L"D:P(A;;GA;;;SY)(A;;GA;;;%ls)",sid)>0) {
        ok=ConvertStringSecurityDescriptorToSecurityDescriptorW(text,SDDL_REVISION_1,out,NULL);
    }
    if(sid) LocalFree(sid);
    if(!CloseHandle(token)) return FALSE;
    return ok;
}
static int setup(struct fixture **out) {
    struct fixture *f;
    PSECURITY_DESCRIPTOR sd=NULL;
    SECURITY_ATTRIBUTES sa;
    BYTE rand[16];
    WCHAR name[96]=L"\\\\.\\pipe\\df-w07-q04-ovl-r1-";
    static const WCHAR hex[]=L"0123456789abcdef";
    size_t i, at=wcslen(name);
    f=(struct fixture *)HeapAlloc(GetProcessHeap(),HEAP_ZERO_MEMORY,sizeof(*f));
    CHECK(f!=NULL);
    /* Process-scoped holder survives any inconclusive cleanup path. */
    f->ctx=(struct df_q04_ovl_context_r1 *)HeapAlloc(
        GetProcessHeap(),HEAP_ZERO_MEMORY,sizeof(*f->ctx));
    CHECK(f->ctx!=NULL && entropy(rand,(ULONG)sizeof(rand)));
    CHECK(entropy(f->pin.scope_sha256,(ULONG)sizeof(f->pin.scope_sha256)));
    for(i=0;i<sizeof(rand);i++) {
        name[at++]=hex[rand[i]>>4];
        name[at++]=hex[rand[i]&15U];
    }
    name[at]=L'\0';
    CHECK(dacl(&sd));
    sa.nLength=(DWORD)sizeof(sa);
    sa.lpSecurityDescriptor=sd;
    sa.bInheritHandle=FALSE;
    f->pin.reader=CreateNamedPipeW(name,
        PIPE_ACCESS_INBOUND|FILE_FLAG_OVERLAPPED|FILE_FLAG_FIRST_PIPE_INSTANCE,
        PIPE_TYPE_BYTE|PIPE_READMODE_BYTE|PIPE_WAIT|PIPE_REJECT_REMOTE_CLIENTS,
        1,0,512,0,&sa);
    CHECK(LocalFree(sd)==NULL && f->pin.reader!=INVALID_HANDLE_VALUE);
    f->pin.event=CreateEventW(NULL,TRUE,FALSE,NULL);
    f->connect.hEvent=CreateEventW(NULL,TRUE,FALSE,NULL);
    CHECK(f->pin.event!=NULL && f->connect.hEvent!=NULL);
    f->writer=CreateFileW(name,GENERIC_WRITE,0,NULL,OPEN_EXISTING,
        SECURITY_SQOS_PRESENT|SECURITY_IDENTIFICATION,NULL);
    CHECK(f->writer!=INVALID_HANDLE_VALUE);
    if(!ConnectNamedPipe(f->pin.reader,&f->connect)) {
        CHECK(GetLastError()==ERROR_PIPE_CONNECTED);
    }
    CHECK(CloseHandle(f->connect.hEvent));
    f->connect.hEvent=NULL;
    *out=f;
    return 1;
}
static int close_writer(struct fixture *f,LPCVOID bytes,DWORD size) {
    DWORD wrote=0;
    if(size) CHECK(WriteFile(f->writer,bytes,size,&wrote,NULL) && wrote==size);
    CHECK(CloseHandle(f->writer));
    f->writer=NULL;
    return 1;
}
static int bytes_are(const BYTE *s,size_t n,BYTE value) {
    size_t i; for(i=0;i<n;i++) if(s[i]!=value) return 0;
    return 1;
}
static int settle(struct fixture *f) {
    const ULONGLONG end=GetTickCount64()+2000;
    while(!df_q04_ovl_try_reap_r1(f->ctx)) {
        /* Do not re-cancel, reissue, clear, or close a possible pending IRP. */
        if(GetTickCount64()>=end) return 0;
        Sleep(5);
    }
    return 1;
}
static int take_case(DWORD size,BOOL enabled,BOOL timeout,
    enum df_q04_ovl_result_r1 want,const char *label) {
    struct fixture *f=NULL;
    struct df_q04_ovl_raw_r1 out;
    BYTE source[34];
    enum df_q04_ovl_result_r1 result;
    BOOL pending;
    ULONGLONG start, elapsed;
    size_t i;
    CHECK(setup(&f));
    for(i=0;i<sizeof(source);i++) source[i]=(BYTE)(33U+i);
    if(!timeout) CHECK(close_writer(f,source,size));
    f->enabled=enabled;
    f->allow_open_writer_for_timeout=timeout;
    active=f;
    start=GetTickCount64();
    f->pin.exclusive_deadline=start+(timeout?700ULL:3500ULL);
    memset(&out,0xA5,sizeof(out));
    result=df_q04_capture_overlapped_eof_once_r1(f->ctx,&f->pin,&out);
    elapsed=GetTickCount64()-start;
    pending=f->ctx->state==DF_Q04_OVL_KERNEL_PENDING_R1;
    if(f->consumed!=enabled)
        printf("Q04_CLAIM_MISMATCH name=%s result=%u state=%u consumed=%u expected=%u\n",
            label,(unsigned)result,(unsigned)f->ctx->state,(unsigned)f->consumed,(unsigned)enabled);
    CHECK(f->consumed==enabled);
    if(timeout) {
        CHECK(result==DF_Q04_OVL_DEADLINE_R1 || result==DF_Q04_OVL_PENDING_HOLD_R1);
        CHECK(f->ctx->cancel_requested && elapsed>=650);
        if(pending) {
            memset(&out,0xA5,sizeof(out));
            CHECK(!df_q04_ovl_retire_private_r1(f->ctx));
            CHECK(df_q04_capture_overlapped_eof_once_r1(f->ctx,&f->pin,&out)==
                  DF_Q04_OVL_PENDING_HOLD_R1);
            CHECK(bytes_are(out.bytes,sizeof(out.bytes),0xA5));
        } else {
            CHECK(bytes_are(out.bytes,sizeof(out.bytes),0));
        }
        CHECK(settle(f));
        CHECK(close_writer(f,NULL,0));
    } else {
        CHECK(result==want && !pending && !f->ctx->cancel_requested);
        if(result==DF_Q04_OVL_FRAME_RAW_EOF_R1) {
            CHECK(memcmp(out.bytes,source,sizeof(out.bytes))==0);
        } else {
            CHECK(bytes_are(out.bytes,sizeof(out.bytes),0));
        }
    }
    SecureZeroMemory(&out,sizeof(out));
    CHECK(df_q04_ovl_retire_private_r1(f->ctx));
    CHECK(f->ctx->state==DF_Q04_OVL_SPENT_R1);
    CHECK(bytes_are(f->ctx->raw,sizeof(f->ctx->raw),0));
    CHECK(bytes_are((const BYTE *)&f->ctx->request,sizeof(f->ctx->request),0));
    memset(&out,0xA5,sizeof(out));
    CHECK(df_q04_capture_overlapped_eof_once_r1(f->ctx,&f->pin,&out)==DF_Q04_OVL_HOLD_R1);
    CHECK(bytes_are(out.bytes,sizeof(out.bytes),0));
    CHECK(CloseHandle(f->pin.event));
    CHECK(CloseHandle(f->pin.reader));
    active=NULL;
    CHECK(HeapFree(GetProcessHeap(),0,f->ctx));
    CHECK(HeapFree(GetProcessHeap(),0,f));
    printf("Q04_OVERLAPPED %s pass result=%u initially_pending=%u\n",
        label,(unsigned)result,(unsigned)pending);
    return 1;
}
int main(void) {
    if(!take_case(33,TRUE,FALSE,DF_Q04_OVL_FRAME_RAW_EOF_R1,"exact33_raw_eof") ||
       !take_case(32,TRUE,FALSE,DF_Q04_OVL_SHORT_R1,"short32") ||
       !take_case(0,TRUE,FALSE,DF_Q04_OVL_SHORT_R1,"empty_closed") ||
       !take_case(34,TRUE,FALSE,DF_Q04_OVL_EXTRA_R1,"extra34") ||
       !take_case(33,FALSE,FALSE,DF_Q04_OVL_UNBOUND_R1,"claim_denied") ||
       !take_case(0,TRUE,TRUE,DF_Q04_OVL_DEADLINE_R1,"pending_deadline_reap"))
        return 1;
    puts("Q04_OVERLAPPED_TOTAL cases=6 fixture_only=true production_ports_bound=0");
    return 0;
}
