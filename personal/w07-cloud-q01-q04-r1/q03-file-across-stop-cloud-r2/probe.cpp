// R2. New session, not a retry on R1. Sole first registrant; one exact unsuffixed base.
// https://learn.microsoft.com/en-us/windows/win32/etw/logging-mode-constants
// https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nf-evntrace-controltracew
// https://learn.microsoft.com/en-us/windows/win32/etw/configuring-and-starting-a-private-logger-session
// Q03 FILE across-STOP continuity only. Not escrow, loss qualification or independent observation.
// https://learn.microsoft.com/en-us/windows/win32/api/evntrace/ns-evntrace-event_trace_logfilew
// https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-reopenfile
// https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getfilesizeex
// E3 mode, diagnostic only. See Microsoft: Configuring and Starting a Private Logger Session;
// EVENT_TRACE_PROPERTIES.LogFileNameOffset; ControlTraceW; ProcessTrace.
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
#include <cwchar>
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
static ULONG verifiedReads{};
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
DWORD pinIdentity(HANDLE h, Pin& pin) {
  SetLastError(ERROR_SUCCESS);
  if(!identify(h,pin.id,pin.bytes)) {
    DWORD rc=GetLastError();
    printf("identity_failed win32_error=%lu\n",rc);
    return rc ? rc : ERROR_INVALID_DATA;
  }
  FILE_ID_128 zeroId{};
  if(!memcmp(&zeroId,&pin.id.FileId,sizeof zeroId) ||
     pin.bytes<0 || pin.bytes>2097152) return ERROR_INVALID_DATA;
  return ERROR_SUCCESS;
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
  // The first and only registrant of this fresh provider uses the configured
  // base name. Do not infer a second path or enumerate on error.
  wchar_t target[1024]{};
  const DWORD len=GetFullPathNameW(L"trace\\q03.etl",1024,target,nullptr);
  if(!len || len>900 || _wcsicmp(target,argv[1]) || wcscpy_s(start.file,target)) return 3;
  setvbuf(stdout,nullptr,_IONBF,0);
  File dir;
  if(!pinDirectory(dir)) { printf("HOLD directory last_error_snapshot=%lu\n",GetLastError()); return 17; }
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
  LONGLONG wrote{};
  if(!e) {
    EVENT_DESCRIPTOR desc{}; desc.Id=1; desc.Level=TRACE_LEVEL_INFORMATION; desc.Keyword=1;
    EVENT_DATA_DESCRIPTOR data{};
    EventDataDescCreate(&data,&marker,sizeof marker);
    e=EventWrite(reg,&desc,1,&data); wrote=stamp(); printf("write=%lu qpc_end=%lld\n",e,wrote);
  }
  // One explicit private-session FLUSH, before the first file open. No
  // update, redirection or enum. A successful FLUSH is not custody evidence.
  Props flush{}; init(flush);
  LONGLONG flushIn{},flushOut{};
  if(!e && wrote<queryOut) e=ERROR_INVALID_DATA;
  if(!e) {
    flushIn=stamp();
    e=ControlTraceW(trace,nullptr,&flush.p,EVENT_TRACE_CONTROL_FLUSH);
    flushOut=stamp();
    snapshot("flushed",e,flush,flushIn,flushOut);
    if(!e) {
      const auto& f=flush.p;
      const bool slotted=f.LogFileNameOffset==offsetof(Props,file) &&
                          std::wmemchr(flush.file,0,1025)!=nullptr;
      const bool nonempty=slotted && flush.file[0]!=0;
      printf("flush_filename_slot=%d nonempty=%d configured_match=%d\n",
             slotted,nonempty,nonempty && !_wcsicmp(target,flush.file));
      if(f.LogFileMode!=mode || f.EnableFlags || !IsEqualGUID(session,f.Wnode.Guid) ||
         f.BuffersWritten<b.BuffersWritten || f.LogBuffersLost || f.EventsLost ||
         f.RealTimeBuffersLost || flushIn<wrote || flushOut<flushIn) e=ERROR_INVALID_DATA;
    }
  }
  File anchor;
  Pin before{};
  const auto pinIn=stamp();
  if(!e) {
    anchor.h=CreateFileW(target,FILE_READ_ATTRIBUTES,FILE_SHARE_READ|FILE_SHARE_WRITE,
                          nullptr,OPEN_EXISTING,FILE_FLAG_OPEN_REPARSE_POINT,nullptr);
    if(anchor.h==INVALID_HANDLE_VALUE) {
      const DWORD rc=GetLastError();
      printf("pre_stop_open_failed win32_error=%lu\n",rc);
      e=rc ? rc : ERROR_INVALID_DATA;
    } else e=pinIdentity(anchor.h,before);
  }
  const auto pinOut=stamp();
  printf("pre_stop_gate_or_upstream_failure=%lu configured_base_only=1 qpc_begin=%lld qpc_end=%lld bytes=%lld\n",
         e,pinIn,pinOut,before.bytes);
  if(!e && (pinIn<flushOut || pinOut<pinIn)) e=ERROR_INVALID_DATA;
  const auto stopIn=stamp();
  const ULONG stopped=ControlTraceW(trace,nullptr,&stop.p,EVENT_TRACE_CONTROL_STOP);
  const auto stopOut=stamp();
  snapshot("terminal",stopped,stop,stopIn,stopOut);
  const ULONG removed=EventUnregister(reg);
  printf("stop=%lu unregister=%lu\n",stopped,removed);
  if(stopped || removed || e) {
    const bool a=anchor.close(), d=dir.close();
    printf("HOLD before_read gate=%lu anchor_close_ok=%d dir_close_ok=%d\n",e,a,d);
    return 6;
  }
  const auto& p=stop.p;
  printf("stop_mode=%lu events_lost=%lu file_lost=%lu rt_lost=%lu buffers=%lu\n",p.LogFileMode,p.EventsLost,p.LogBuffersLost,p.RealTimeBuffersLost,p.BuffersWritten);
  if(p.LogFileMode!=mode || p.EnableFlags || !IsEqualGUID(session,p.Wnode.Guid) ||
     p.BuffersWritten<b.BuffersWritten || p.LogBuffersLost<b.LogBuffersLost ||
     p.EventsLost<b.EventsLost || p.RealTimeBuffersLost<b.RealTimeBuffersLost ||
     p.BuffersWritten<flush.p.BuffersWritten || stopIn<pinOut || stopOut<=stopIn) return 14;
  printf("delta_file=%lu delta_events=%lu delta_rt=%lu prefilled_guid_mode=1\n",
         p.LogBuffersLost-b.LogBuffersLost,p.EventsLost-b.EventsLost,p.RealTimeBuffersLost-b.RealTimeBuffersLost);
  // Different access and sharing on the object obtained before STOP.
  // No path-based fallback; pre-STOP size is informational (ETW may flush).
  Pin after{},original{},held{},finalAnchor{};
  File etl;
  const auto reopenIn=stamp();
  e=pinIdentity(anchor.h,after);
  if(e || memcmp(&before.id,&after.id,sizeof before.id)) {
    printf("HOLD anchor_after_stop status=%lu\n",e); return 18;
  }
  etl.h=ReOpenFile(anchor.h,GENERIC_READ,FILE_SHARE_READ,FILE_FLAG_OPEN_REPARSE_POINT);
  if(etl.h==INVALID_HANDLE_VALUE) {
    const auto rc=GetLastError();
    printf("HOLD reopen_failed win32_error=%lu\n",rc); return 19;
  }
  const auto reopenOut=stamp();
  printf("reopen_ok=1 qpc_begin=%lld qpc_end=%lld\n",reopenIn,reopenOut);
  if(reopenIn<stopOut || reopenOut<reopenIn) return 20;
  SetLastError(ERROR_SUCCESS);
  if(!describe(etl.h,original) || memcmp(&original.id,&before.id,sizeof before.id) ||
     after.bytes!=original.bytes) {
    const auto rc=GetLastError();
    printf("HOLD first_read last_error_snapshot=%lu\n",rc); return 21;
  }
  // OpenTraceW still consumes a path; marker proves expected payload, not
  // that the consumer has taken our handle. Restrictive reopen stays alive.
  EVENT_TRACE_LOGFILEW log{};
  log.LogFileName=target;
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
  SetLastError(ERROR_SUCCESS);
  if(!describe(etl.h,held) || !match(held,original) ||
     pinIdentity(anchor.h,finalAnchor) || finalAnchor.bytes!=held.bytes ||
     memcmp(&finalAnchor.id,&held.id,sizeof held.id)) {
    const auto rc=GetLastError();
    printf("HOLD final_read last_error_snapshot=%lu\n",rc); return 23;
  }
  const auto verified=stamp();
  const bool fileClosed=etl.close(),anchorClosed=anchor.close(),dirClosed=dir.close();
  if(!fileClosed || !anchorClosed || !dirClosed || verifiedReads!=2 || verified<=reopenOut) return 24;
  printf("across_stop_pin=1 qpc_verified=%lld checks_eof=%lu bytes=%lld same_file_id=1 sha256_stable=1 handles_closed=1 etl_sha256=",verified,verifiedReads,held.bytes);
  for(auto x:held.sha)printf("%02x",static_cast<unsigned>(x));
  printf("\n");
  // Header total never substitutes for the actual LogBuffersLost pair.
  if(h.LogFileMode!=mode || p.RealTimeBuffersLost || h.EventsLost!=p.EventsLost ||
     h.BuffersLost!=p.LogBuffersLost || !p.BuffersWritten || p.BuffersWritten!=h.BuffersWritten) return 13;
  if(p.EventsLost || p.LogBuffersLost) return 22; // preserve unexpected-loss diagnostic only
  printf("file_loss_positive=0 original_hold=1 independent_observer=0 consumer_path_only=1 independent_escrow=0\n");
  return 0;
}
