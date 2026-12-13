// E3 mode, diagnostic only. See Microsoft: Configuring and Starting a Private Logger Session;
// EVENT_TRACE_PROPERTIES.LogFileNameOffset (PID suffix); ControlTraceW; ProcessTrace.
#define WIN32_LEAN_AND_MEAN
#define _WIN32_WINNT 0x0A00
#include <windows.h>
#include <objbase.h>
#include <bcrypt.h>
#include <evntrace.h>
#include <evntcons.h>
#include <evntprov.h>
#include <cstddef>
#include <cstdio>
#include <cstring>
struct Props { EVENT_TRACE_PROPERTIES p; wchar_t name[1025]; wchar_t file[1025]; };
constexpr ULONG mode = EVENT_TRACE_PRIVATE_LOGGER_MODE | EVENT_TRACE_PRIVATE_IN_PROC | EVENT_TRACE_FILE_MODE_SEQUENTIAL;
static_assert(mode==0x20801);
GUID provider{}, marker{}, session{};
struct File {
  HANDLE h=INVALID_HANDLE_VALUE;
  bool close() {
    if(h==INVALID_HANDLE_VALUE) return true;
    const auto old=h;
    h=INVALID_HANDLE_VALUE;
    return !!CloseHandle(old);
  }
  ~File(){ close(); }
};
bool identify(HANDLE h,FILE_ID_INFO& id,LONGLONG& n) {
  LARGE_INTEGER sz{};
  FILE_ATTRIBUTE_TAG_INFO tag{};
  if(GetFileType(h)!=FILE_TYPE_DISK ||
     !GetFileInformationByHandleEx(h,FileAttributeTagInfo,&tag,sizeof tag) ||
     (tag.FileAttributes&(FILE_ATTRIBUTE_REPARSE_POINT|FILE_ATTRIBUTE_DIRECTORY)) ||
     !GetFileInformationByHandleEx(h,FileIdInfo,&id,sizeof id) ||
     !GetFileSizeEx(h,&sz)) return false;
  n=sz.QuadPart;
  return true;
}
// Microsoft CreateFileW: withholding FILE_SHARE_DELETE excludes DELETE access
// (also used for rename). A private hosted workspace is assumed; OpenTraceW
// is path-based, not a consumer of our handle. No claim of independent custody.
struct Pin {
  FILE_ID_INFO id{};
  LONGLONG bytes{};
  BYTE sha[32]{};
};
static BYTE scratch[2097152]{};
static Pin original;
static wchar_t target[1024]{};
static ULONG pathAtEvent{}, verifiedReads{};
bool describe(HANDLE h,Pin& v) {
  LARGE_INTEGER zero{}; DWORD got{},extra=1; BYTE end{}; FILE_ID_128 nullId{};
  if(!identify(h,v.id,v.bytes) || v.bytes<=0 || v.bytes>2097152 ||
     !memcmp(&nullId,&v.id.FileId,sizeof nullId) ||
     !SetFilePointerEx(h,zero,nullptr,FILE_BEGIN) ||
     !ReadFile(h,scratch,static_cast<DWORD>(v.bytes),&got,nullptr) || got!=v.bytes ||
     !ReadFile(h,&end,1,&extra,nullptr) || extra!=0 ||
     BCryptHash(BCRYPT_SHA256_ALG_HANDLE,nullptr,0,scratch,got,v.sha,32)!=0) return false;
  FILE_ID_INFO id{}; LONGLONG bytes{};
  if(!identify(h,id,bytes) || bytes!=v.bytes || memcmp(&id,&v.id,sizeof id)) return false;
  ++verifiedReads;
  return true;
}
bool match(const Pin& a,const Pin& b) {
  return a.bytes==b.bytes && !memcmp(a.sha,b.sha,32) && !memcmp(&a.id,&b.id,sizeof a.id);
}
bool checkPath(const wchar_t* path,Pin& v) {
  File f;
  f.h=CreateFileW(path,GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,
                  FILE_FLAG_OPEN_REPARSE_POINT,nullptr);
  return f.h!=INVALID_HANDLE_VALUE && describe(f.h,v) && f.close();
}
bool pinDirectory(File& dir) {
  dir.h=CreateFileW(L"trace",FILE_READ_ATTRIBUTES,FILE_SHARE_READ,nullptr,OPEN_EXISTING,
                   FILE_FLAG_BACKUP_SEMANTICS|FILE_FLAG_OPEN_REPARSE_POINT,nullptr);
  FILE_ATTRIBUTE_TAG_INFO tag{};
  return dir.h!=INVALID_HANDLE_VALUE &&
         GetFileInformationByHandleEx(dir.h,FileAttributeTagInfo,&tag,sizeof tag) &&
         (tag.FileAttributes&FILE_ATTRIBUTE_DIRECTORY) && !(tag.FileAttributes&FILE_ATTRIBUTE_REPARSE_POINT);
}
// Private in-proc ETW only. ControlTraceW uses a private LogFileMode input.
// ReadFile: synchronous TRUE+zero-byte result at EOF; ID includes volume.
// https://learn.microsoft.com/en-us/windows/win32/fileio/testing-for-the-end-of-a-file
// https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_id_info
// https://learn.microsoft.com/en-us/windows/win32/api/evntrace/ns-evntrace-trace_logfile_header
// Snapshot mode/GUID are also supplied as INPUT: matches alone are not provenance.
LONGLONG stamp() { LARGE_INTEGER t{};return QueryPerformanceCounter(&t)?t.QuadPart:0; }
void snapshot(const char* phase,ULONG status,const Props& v,LONGLONG begin,LONGLONG end) {
  const auto& p=v.p;
  printf("%s status=%lu qpc_begin=%lld qpc_end=%lld mode=%lu buffers=%lu events_lost=%lu file_lost=%lu rt_lost=%lu offset=%lu guid_agrees=%d\n",
   phase,status,begin,end,p.LogFileMode,p.BuffersWritten,p.EventsLost,p.LogBuffersLost,p.RealTimeBuffersLost,
   p.LogFileNameOffset,!!IsEqualGUID(p.Wnode.Guid,session));
}
ULONG seen{}, exact{};
void WINAPI consume(PEVENT_RECORD r) {
  const auto &h = r->EventHeader;
  if (!IsEqualGUID(h.ProviderId,provider)) return;
  ++seen;
  Pin live{};
  if(seen==1 && checkPath(target,live) && match(live,original)) ++pathAtEvent;
  if (h.ProcessId==GetCurrentProcessId() && h.EventDescriptor.Id==1 &&
      r->UserDataLength==sizeof marker && r->UserData && !memcmp(r->UserData,&marker,sizeof marker)) ++exact;
}
void init(Props& v) {
  v.p.Wnode.BufferSize=sizeof v;
  v.p.Wnode.Flags=WNODE_FLAG_TRACED_GUID;
  v.p.Wnode.Guid=session;
  v.p.LogFileMode=mode;
  v.p.LoggerNameOffset=offsetof(Props,name);
  v.p.LogFileNameOffset=offsetof(Props,file);
}
int wmain(int argc,wchar_t** argv) {
  if (argc!=2 || wcslen(argv[1])>900 || FAILED(CoCreateGuid(&provider)) ||
      FAILED(CoCreateGuid(&session)) || FAILED(CoCreateGuid(&marker))) return 1;
  wchar_t name[64]=L"DF-Q03-";
  if (!StringFromGUID2(session,name+7,57)) return 2;
  Props start{},baseline{},stop{}; init(start); init(baseline); init(stop);
  start.p.Wnode.ClientContext=1;
  start.p.BufferSize=16; start.p.MaximumFileSize=2;
  if (wcscpy_s(start.file,argv[1])) return 3;
  File dir;
  if(!pinDirectory(dir)) return 17;
  REGHANDLE reg{};
  ULONG e=EventRegister(&provider,nullptr,nullptr,&reg);
  printf("register=%lu\n",e); if(e) return 4;
  TRACEHANDLE trace{};
  e=StartTraceW(&trace,name,&start.p);
  printf("start=%lu\n",e);
  if(e) { printf("unregister=%lu\n",EventUnregister(reg)); return 5; }
  // Exactly one fresh controller handle; one baseline before any enable/write.
  const auto queryIn=stamp();
  const ULONG queried=ControlTraceW(trace,nullptr,&baseline.p,EVENT_TRACE_CONTROL_QUERY);
  const auto queryOut=stamp();
  snapshot("baseline",queried,baseline,queryIn,queryOut);
  const auto& b=baseline.p;
  e=queried;
  if(!e && (b.LogFileMode!=mode || b.EnableFlags || !IsEqualGUID(b.Wnode.Guid,session) ||
      b.EventsLost || b.LogBuffersLost || b.RealTimeBuffersLost ||
      queryIn<=0 || queryOut<queryIn)) e=ERROR_INVALID_DATA;
  if(!e) e=EnableTraceEx2(trace,&provider,EVENT_CONTROL_CODE_ENABLE_PROVIDER,TRACE_LEVEL_INFORMATION,1,0,3000,nullptr);
  printf("baseline_and_enable_gate=%lu\n",e);
  if(!e) {
    EVENT_DESCRIPTOR desc{}; desc.Id=1; desc.Level=TRACE_LEVEL_INFORMATION; desc.Keyword=1;
    EVENT_DATA_DESCRIPTOR data{};
    EventDataDescCreate(&data,&marker,sizeof marker);
    e=EventWrite(reg,&desc,1,&data); printf("write=%lu\n",e);
  }
  const auto stopIn=stamp();
  const ULONG stopped=ControlTraceW(trace,nullptr,&stop.p,EVENT_TRACE_CONTROL_STOP);
  const auto stopOut=stamp();
  snapshot("terminal",stopped,stop,stopIn,stopOut);
  const ULONG removed=EventUnregister(reg);
  printf("stop=%lu unregister=%lu\n",stopped,removed);
  if(stopped || removed || e) return 6;
  const auto& p=stop.p;
  printf("stop_mode=%lu events_lost=%lu file_lost=%lu rt_lost=%lu buffers=%lu\n",p.LogFileMode,p.EventsLost,p.LogBuffersLost,p.RealTimeBuffersLost,p.BuffersWritten);
  if(p.LogFileMode!=mode || p.EnableFlags || !IsEqualGUID(session,p.Wnode.Guid) ||
     p.BuffersWritten<b.BuffersWritten || p.LogBuffersLost<b.LogBuffersLost ||
     p.EventsLost<b.EventsLost || p.RealTimeBuffersLost<b.RealTimeBuffersLost ||
     stopIn<=queryOut || stopOut<=stopIn) return 14;
  printf("delta_file=%lu delta_events=%lu delta_rt=%lu prefilled_guid_mode=1\n",
         p.LogBuffersLost-b.LogBuffersLost,p.EventsLost-b.EventsLost,p.RealTimeBuffersLost-b.RealTimeBuffersLost);
  // Only the fresh, dedicated directory can contain the PID-suffixed ETL.
  WIN32_FIND_DATAW d{}; HANDLE f=FindFirstFileW(L"trace\\*",&d);
  if(f==INVALID_HANDLE_VALUE) return 7;
  unsigned files=0; wchar_t actual[1024]{};
  do {
    if(!wcscmp(d.cFileName,L".") || !wcscmp(d.cFileName,L"..")) continue;
    ++files;
    if(d.dwFileAttributes&(FILE_ATTRIBUTE_REPARSE_POINT|FILE_ATTRIBUTE_DIRECTORY) ||
       d.nFileSizeHigh || !d.nFileSizeLow || d.nFileSizeLow>2097152) { FindClose(f); return 8; }
    swprintf_s(actual,L"trace\\%s",d.cFileName);
  } while(FindNextFileW(f,&d));
  const DWORD last=GetLastError();
  if(!FindClose(f) || last!=ERROR_NO_MORE_FILES || files!=1) return 9;
  wchar_t full[1024]{};
  const DWORD len=GetFullPathNameW(actual,1024,full,nullptr);
  if(!len || len>=1024) return 10;
  // Custody begins AFTER STOP. Held file and separate path reopens must
  // match by size, volume + 128-bit id, all bytes SHA-256 and exact EOF.
  // OpenTraceW itself is still path-based, NOT a same-handle operation.
  File etl;
  if(wcscpy_s(target,full)) return 18;
  etl.h=CreateFileW(target,GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,
                    FILE_FLAG_OPEN_REPARSE_POINT,nullptr);
  Pin pre{};
  if(etl.h==INVALID_HANDLE_VALUE || !describe(etl.h,original) ||
     !checkPath(target,pre) || !match(pre,original)) return 19;
  EVENT_TRACE_LOGFILEW log{};
  log.LogFileName=full;
  log.ProcessTraceMode=PROCESS_TRACE_MODE_EVENT_RECORD;
  log.EventRecordCallback=consume;
  TRACEHANDLE read=OpenTraceW(&log);
  if(read==INVALID_PROCESSTRACE_HANDLE) { printf("open_error=%lu\n",GetLastError()); return 11; }
  const ULONG processed=ProcessTrace(&read,1,nullptr,nullptr);
  const ULONG closed=CloseTrace(read);
  const auto& h=log.LogfileHeader;
  printf("process=%lu close=%lu seen=%lu exact=%lu header_mode=%lu header_buffers=%lu header_events_lost=%lu header_buffers_lost=%lu\n",
    processed,closed,seen,exact,h.LogFileMode,h.BuffersWritten,h.EventsLost,h.BuffersLost);
  if(processed || closed || seen!=1 || exact!=1) return 12;
  Pin post{},held{};
  if(pathAtEvent!=1 || !checkPath(target,post) || !match(post,original) ||
     !describe(etl.h,held) || !match(held,original)) return 20;
  const bool heldClosed=etl.close(),dirClosed=dir.close();
  if(!heldClosed || !dirClosed || verifiedReads!=5) return 21;
  printf("post_stop_pin=1 reopened_before_during_after=3 checks_eof=%lu bytes=%lld same_file_id=1 sha256_stable=1 handles_closed=1 etl_sha256=",verifiedReads,held.bytes);
  for(auto x:held.sha)printf("%02x",static_cast<unsigned>(x));
  printf("\n");
  // Header total never substitutes for the actual LogBuffersLost pair.
  if(h.LogFileMode!=mode || p.RealTimeBuffersLost || h.EventsLost!=p.EventsLost ||
     h.BuffersLost!=p.LogBuffersLost || !p.BuffersWritten || p.BuffersWritten!=h.BuffersWritten) return 13;
  if(p.EventsLost || p.LogBuffersLost) return 22; // preserve unexpected-loss diagnostic only
  printf("file_loss_positive=0 original_hold=1 independent_observer=0\n");
  return 0;
}
