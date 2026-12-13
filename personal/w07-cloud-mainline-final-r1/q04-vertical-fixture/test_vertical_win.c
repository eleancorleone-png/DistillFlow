/* Hosted-test-only fresh vertical slice; never link into a real provider. */
#define main q04_archive_test_main_unused
#define df_q04_ovl_claim_existing_transport_r1 archive_fixture_claim
#include "../q04-overlapped-native/test_overlapped_win.c"
#undef df_q04_ovl_claim_existing_transport_r1
#undef main
#include "q04_k_capture_one_r1.h"
#include "q04_observe33_held_r1.c"

static const BYTE fixed_payload[]="E0123456789abcdef0123456789abcdef";
static const BYTE fixed_sha[32]={0xc6,0x99,0x47,0x30,0x3d,0xd3,0x65,0xee,
 0x98,0x8c,0xe4,0x39,0xd4,0x90,0xbd,0xc8,0xf2,0x16,0x80,0xbe,0xc2,0x47,0x50,
 0x88,0x43,0xf5,0x40,0x41,0x13,0xe1,0x85,0x69};
static struct {
    struct fixture *transport;
    struct df_q04_k_capture_pin_r1 k;
    struct read33_lease w;
    HANDLE seal;
    volatile LONG k_spent,w_spent;
    BOOL revoked,terminal,raw_eof;
} run;

BOOL df_q04_ovl_claim_existing_transport_r1(const struct df_q04_ovl_pin_r1 *p,
    const struct df_q04_ovl_context_r1 *c) {
    return !run.revoked && run.k_spent==1 && p==&run.transport->pin &&
           archive_fixture_claim(p,c);
}
BOOL df_q04_k_verify_capture_origin_r1(const struct df_q04_k_capture_pin_r1 *p,
    enum df_q04_k_source_cut_r1 cut) {
    return p==&run.k && !run.revoked && run.terminal && !run.transport->writer &&
        p->borrowed_stdout_read==run.transport->pin.reader &&
        !memcmp(p->scope_sha256,run.transport->pin.scope_sha256,32) &&
        !memcmp(p->expected_sha256,fixed_sha,32) &&
        (cut==DF_Q04_K_ENTRY_R1 || (cut==DF_Q04_K_AFTER_R1 && run.raw_eof));
}
enum df_q04_k_once_r1 df_q04_k_claim_capture_once_r1(
    const struct df_q04_k_capture_pin_r1 *p,const struct df_q04_obs_process_sample *s) {
    if(!df_q04_k_verify_capture_origin_r1(p,DF_Q04_K_ENTRY_R1) || !s || !s->signaled ||
       s->pid!=p->process.expected_pid || s->creation_filetime!=p->process.expected_creation_filetime ||
       s->exit_code || GetTickCount64()>=p->exclusive_deadline ||
       InterlockedCompareExchange(&run.k_spent,1,0)!=0) return DF_Q04_K_ONCE_HOLD_R1;
    return DF_Q04_K_ONCE_BOUNDED_SPENT_R1;
}
enum df_q04_k_read_r1 df_q04_k_read_raw_eof_once_r1(
    const struct df_q04_k_capture_pin_r1 *p,BYTE *raw,DWORD cap,DWORD *got) {
    struct df_q04_ovl_raw_r1 held_out={0};
    enum df_q04_ovl_result_r1 r;
    if(!raw || !got || cap!=34 || run.k_spent!=1 || run.raw_eof ||
       !df_q04_k_verify_capture_origin_r1(p,DF_Q04_K_ENTRY_R1)) return DF_Q04_K_IO_UNKNOWN_R1;
    *got=0;
    r=df_q04_capture_overlapped_eof_once_r1(run.transport->ctx,&run.transport->pin,&held_out);
    if(r==DF_Q04_OVL_FRAME_RAW_EOF_R1) {
        memcpy(raw,held_out.bytes,33); *got=33; run.raw_eof=TRUE;
    }
    SecureZeroMemory(&held_out,sizeof(held_out));
    if(r==DF_Q04_OVL_FRAME_RAW_EOF_R1) return DF_Q04_K_IO_RAW_EOF_R1;
    if(r==DF_Q04_OVL_SHORT_R1) return DF_Q04_K_IO_SHORT_R1;
    if(r==DF_Q04_OVL_EXTRA_R1) return DF_Q04_K_IO_EXTRA_R1;
    return DF_Q04_K_IO_UNKNOWN_R1;
}

static int launch_exact(void) {
    WCHAR exe[MAX_PATH], command[2*MAX_PATH], windows[MAX_PATH], env[MAX_PATH+32];
    WCHAR *leaf;
    STARTUPINFOEXW si;
    PROCESS_INFORMATION pi;
    SIZE_T size=0;
    DWORD n;
    UINT wn;
    HANDLE writer=run.transport->writer, process=NULL;
    FILETIME born,died,k,u;
    int m;
    BOOL made;
    memset(&si,0,sizeof(si)); memset(&pi,0,sizeof(pi));
    n=GetModuleFileNameW(NULL,exe,_countof(exe));
    CHECK(n>0 && n<_countof(exe));
    leaf=wcsrchr(exe,L'\\');
    CHECK(leaf!=NULL && wcscpy_s(leaf+1,_countof(exe)-(size_t)(leaf+1-exe),L"q04-e-exact.exe")==0);
    CHECK(swprintf_s(command,_countof(command),L"\"%ls\" 0123456789abcdef0123456789abcdef",exe)>0);
    wn=GetWindowsDirectoryW(windows,_countof(windows));
    CHECK(wn>0 && wn<_countof(windows));
    m=swprintf_s(env,_countof(env),L"SystemRoot=%ls",windows);
    CHECK(m>0 && (size_t)m+1<_countof(env)); env[m+1]=L'\0';
    CHECK(!InitializeProcThreadAttributeList(NULL,1,0,&size) && size);
    si.lpAttributeList=(LPPROC_THREAD_ATTRIBUTE_LIST)HeapAlloc(GetProcessHeap(),0,size);
    CHECK(si.lpAttributeList!=NULL && InitializeProcThreadAttributeList(si.lpAttributeList,1,0,&size));
    CHECK(SetHandleInformation(writer,HANDLE_FLAG_INHERIT,HANDLE_FLAG_INHERIT));
    CHECK(UpdateProcThreadAttribute(si.lpAttributeList,0,PROC_THREAD_ATTRIBUTE_HANDLE_LIST,&writer,sizeof(writer),NULL,NULL));
    si.StartupInfo.cb=(DWORD)sizeof(si);
    si.StartupInfo.dwFlags=STARTF_USESTDHANDLES;
    si.StartupInfo.hStdInput=writer; si.StartupInfo.hStdOutput=writer; si.StartupInfo.hStdError=writer;
    made=CreateProcessW(exe,command,NULL,NULL,TRUE,
          EXTENDED_STARTUPINFO_PRESENT|CREATE_NO_WINDOW|CREATE_UNICODE_ENVIRONMENT,env,NULL,
          &si.StartupInfo,&pi);
    DeleteProcThreadAttributeList(si.lpAttributeList);
    CHECK(HeapFree(GetProcessHeap(),0,si.lpAttributeList));
    CHECK(SetHandleInformation(writer,HANDLE_FLAG_INHERIT,0));
    CHECK(made);
    CHECK(CloseHandle(pi.hThread));
    CHECK(close_writer(run.transport,NULL,0));
    if(WaitForSingleObject(pi.hProcess,5000)!=WAIT_OBJECT_0) {
        (void)TerminateProcess(pi.hProcess,79); /* Owned fixture only. */
        (void)WaitForSingleObject(pi.hProcess,2000); (void)CloseHandle(pi.hProcess);
        return 0;
    }
    CHECK(DuplicateHandle(GetCurrentProcess(),pi.hProcess,GetCurrentProcess(),&process,
                      PROCESS_QUERY_LIMITED_INFORMATION|SYNCHRONIZE,FALSE,0));
    CHECK(CloseHandle(pi.hProcess));
    CHECK(GetProcessId(process)==pi.dwProcessId && GetProcessTimes(process,&born,&died,&k,&u));
    run.k.process.borrowed_process=process;
    run.k.process.expected_pid=pi.dwProcessId;
    run.k.process.expected_creation_filetime=df_q04_obs_filetime(born);
    run.terminal=TRUE;
    return 1;
}

static int same_file(HANDLE a,HANDLE b) {
    FILE_ID_INFO x,y;
    return GetFileInformationByHandleEx(a,FileIdInfo,&x,(DWORD)sizeof(x)) &&
           GetFileInformationByHandleEx(b,FileIdInfo,&y,(DWORD)sizeof(y)) &&
           x.VolumeSerialNumber==y.VolumeSerialNumber &&
           !memcmp(x.FileId.Identifier,y.FileId.Identifier,16);
}

int df_q04_read33_acquire_verified_lease_r1(const void *intent,struct read33_lease *out) {
    if(intent!=&run || !out || run.revoked || !run.raw_eof || !run.seal || !run.w.original ||
       GetTickCount64()>=run.w.exclusive_until_tick || !same_file(run.seal,run.w.original) ||
       InterlockedCompareExchange(&run.w_spent,1,0)!=0) return 0;
    memcpy(out,&run.w,sizeof(*out));
    return 1;
}
int df_q04_read33_confirm_verified_lease_r1(const void *intent,const struct read33_lease *lease) {
    return intent==&run && lease && !run.revoked && run.w_spent==1 && run.raw_eof &&
           lease->original==run.w.original && !memcmp(lease->attempt,run.k.scope_sha256,32) &&
           lease->exclusive_until_tick==run.w.exclusive_until_tick &&
           GetTickCount64()<run.w.exclusive_until_tick && same_file(run.seal,lease->original);
}

static int observe_private(struct df_q04_k_private_sample_r1 *sample) {
    WCHAR temp[MAX_PATH], dir[MAX_PATH], leaf[MAX_PATH];
    SECURITY_ATTRIBUTES sa;
    PSECURITY_DESCRIPTOR sd=NULL;
    HANDLE writer, anchor, denied;
    DWORD n,i;
    LARGE_INTEGER step,pos;
    struct read33_private out;
    uint64_t cursor;
    const BYTE *s=run.k.scope_sha256;
    n=GetTempPathW(_countof(temp),temp);
    CHECK(n>0 && n<_countof(temp));
    CHECK(swprintf_s(dir,_countof(dir),L"%lsdf-q04-v1-%02x%02x%02x%02x%02x%02x%02x%02x",temp,
          (unsigned)s[0],(unsigned)s[1],(unsigned)s[2],(unsigned)s[3],
          (unsigned)s[4],(unsigned)s[5],(unsigned)s[6],(unsigned)s[7])>0);
    CHECK(swprintf_s(leaf,_countof(leaf),L"%ls\\original.raw",dir)>0);
    CHECK(dacl(&sd));
    sa.nLength=(DWORD)sizeof(sa); sa.bInheritHandle=FALSE; sa.lpSecurityDescriptor=sd;
    CHECK(CreateDirectoryW(dir,&sa));
    writer=CreateFileW(leaf,GENERIC_WRITE|FILE_READ_ATTRIBUTES,FILE_SHARE_READ,&sa,CREATE_NEW,
                       FILE_ATTRIBUTE_NORMAL|FILE_FLAG_OPEN_REPARSE_POINT,NULL);
    CHECK(LocalFree(sd)==NULL && writer!=INVALID_HANDLE_VALUE);
    CHECK(WriteFile(writer,sample->original,33,&n,NULL) && n==33 && FlushFileBuffers(writer));
    anchor=ReOpenFile(writer,GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_WRITE,FILE_FLAG_OPEN_REPARSE_POINT);
    CHECK(anchor!=INVALID_HANDLE_VALUE && same_file(anchor,writer) && CloseHandle(writer));
    run.seal=ReOpenFile(anchor,GENERIC_READ,FILE_SHARE_READ,FILE_FLAG_OPEN_REPARSE_POINT);
    CHECK(run.seal!=INVALID_HANDLE_VALUE && same_file(anchor,run.seal) && CloseHandle(anchor));
    denied=ReOpenFile(run.seal,GENERIC_WRITE,FILE_SHARE_READ|FILE_SHARE_WRITE,FILE_FLAG_OPEN_REPARSE_POINT);
    if(denied!=INVALID_HANDLE_VALUE) { (void)CloseHandle(denied); return 0; }
    CHECK(GetLastError()==ERROR_SHARING_VIOLATION || GetLastError()==ERROR_ACCESS_DENIED);
    step.QuadPart=7;
    CHECK(SetFilePointerEx(run.seal,step,NULL,FILE_BEGIN));
    run.w.original=ReOpenFile(run.seal,GENERIC_READ,FILE_SHARE_READ,FILE_FLAG_OPEN_REPARSE_POINT);
    CHECK(run.w.original!=INVALID_HANDLE_VALUE && same_file(run.seal,run.w.original));
    CHECK(read33_snapshot(run.w.original,&run.w.expected,&cursor) && cursor==0);
    memcpy(run.w.expected_sha256,fixed_sha,32);
    memcpy(run.w.attempt,run.k.scope_sha256,32);
    CHECK(entropy(run.w.observer,32) && entropy(run.w.source,32) && entropy(run.w.authorization,32));
    run.w.exclusive_until_tick=run.k.exclusive_deadline;
    CHECK(df_q04_read33_once_r1(&run,&out)==DF_READ33_OBSERVED_PRIVATE_ONLY && run.w_spent==1);
    CHECK(!memcmp(out.bytes,sample->original,33) && !memcmp(out.sha256,fixed_sha,32));
    step.QuadPart=0;
    CHECK(SetFilePointerEx(run.seal,step,&pos,FILE_CURRENT) && pos.QuadPart==7);
    CHECK(read33_snapshot(run.w.original,&run.w.expected,&cursor) && cursor==33);
    df_q04_read33_wipe_r1(&out);
    CHECK(bytes_are(out.bytes,sizeof(out.bytes),0) && bytes_are(out.sha256,sizeof(out.sha256),0));
    SecureZeroMemory(sample,sizeof(*sample));
    CHECK(CloseHandle(run.w.original) && CloseHandle(run.seal));
    CHECK(DeleteFileW(leaf) && RemoveDirectoryW(dir));
    i=GetFileAttributesW(dir);
    CHECK(i==INVALID_FILE_ATTRIBUTES && (GetLastError()==ERROR_FILE_NOT_FOUND || GetLastError()==ERROR_PATH_NOT_FOUND));
    return 1;
}

static int attempt(BOOL revoked) {
    struct df_q04_k_private_sample_r1 sample;
    struct fixture *f=NULL;
    enum df_q04_k_result_r1 k;
    CHECK(setup(&f));
    run.transport=f;
    active=f;
    f->enabled=TRUE;
    run.k.borrowed_stdout_read=f->pin.reader;
    memcpy(run.k.scope_sha256,f->pin.scope_sha256,32);
    memcpy(run.k.expected_sha256,fixed_sha,32);
    CHECK(launch_exact());
    run.revoked=revoked;
    run.k.exclusive_deadline=f->pin.exclusive_deadline=GetTickCount64()+10000;
    k=df_q04_k_capture_one_receipt_r1(&run.k,&sample);
    if(revoked) {
        CHECK(k==DF_Q04_K_SOURCE_UNBOUND_R1 && !run.k_spent && !run.raw_eof &&
              !run.w_spent && !f->consumed && bytes_are(sample.original,sizeof(sample.original),0));
    } else {
        CHECK(k==DF_Q04_K_MEMORY_SAMPLE_ONLY_R1 && run.raw_eof && run.k_spent==1 && f->consumed &&
              sample.terminal.signaled && sample.terminal.exit_code==0 &&
              !memcmp(sample.original,fixed_payload,33));
        /* Query the in-memory spent guard only. No replay or second read. */
        CHECK(df_q04_k_claim_capture_once_r1(&run.k,&sample.terminal)==DF_Q04_K_ONCE_HOLD_R1);
        CHECK(observe_private(&sample));
        CHECK(f->ctx->state==DF_Q04_OVL_SPENT_R1 && df_q04_ovl_retire_private_r1(f->ctx));
    }
    SecureZeroMemory(&sample,sizeof(sample));
    CHECK(CloseHandle(run.k.process.borrowed_process) && CloseHandle(f->pin.reader) && CloseHandle(f->pin.event));
    CHECK(HeapFree(GetProcessHeap(),0,f->ctx) && HeapFree(GetProcessHeap(),0,f));
    puts(revoked?"Q04_VERTICAL_REVOKED held_k_denied=true capture=0 w=0 production_ports=0":
      "Q04_VERTICAL_PASS real_child_exit0=true k_pr44_raw_eof=33 w_same_object=true independent_cursor=true cleanup=true production_ports=0");
    return 1;
}
int wmain(int argc,wchar_t **argv) {
    if(argc==1) return attempt(FALSE)?0:1;
    if(argc==2 && wcscmp(argv[1],L"--revoked-fixture")==0) return attempt(TRUE)?0:1;
    return 79;
}
