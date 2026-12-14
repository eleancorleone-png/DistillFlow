// Sequential FILE writer diagnostic R3. Build only until separately authorized. No qualification or custody claim.
// Adapted from DistillFlow a3443317: personal/w07-cloud-q01-q04-r1/q03-file-across-stop-cloud-r2/probe.cpp.
// Requires specific new approval, already authorized native controller, a local
// isolated working directory and a reserved 32 hex run token. Do not run in build.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define _WIN32_WINNT 0x0A00
#include <windows.h>
#include <aclapi.h>
#include <objbase.h>
#include <bcrypt.h>
#include <evntrace.h>
#include <evntcons.h>
#include <evntprov.h>
#include <climits>
#include <cstddef>
#include <cstdio>
#include <cstring>
#include <cwchar>
#include <string>
#include "../DF6-W07-Q03-FILE-COMMISSION-PREP-R1/e2_sequential_controller_r1.h"
#include "../DF6-W07-Q03-FILE-MODE-REVIEW-R1/diagnostic_mode_projection.h"
struct Props { EVENT_TRACE_PROPERTIES p; wchar_t name[1025]; wchar_t file[1025]; };
// Private/in-proc bits are not admitted here. No system or kernel provider is enabled.
constexpr ULONG mode = EVENT_TRACE_FILE_MODE_SEQUENTIAL;
static_assert(mode==1);
namespace diag = df6::q03_mode_diagnostic;
static_assert(EVENT_TRACE_STOP_ON_HYBRID_SHUTDOWN == diag::stop_on_hybrid);
constexpr bool permittedDiagnosticMode(ULONG raw) {
  return raw == mode || raw == (mode|EVENT_TRACE_STOP_ON_HYBRID_SHUTDOWN);
}
static_assert(permittedDiagnosticMode(1) && permittedDiagnosticMode(0x00400001));
static_assert(!permittedDiagnosticMode(0x00400002) && !permittedDiagnosticMode(0x00400101));
ULONGLONG utcFileTime() {
  FILETIME ft{};GetSystemTimePreciseAsFileTime(&ft);
  return (static_cast<ULONGLONG>(ft.dwHighDateTime)<<32)|ft.dwLowDateTime;
}
void printClock(const char* phase,ULONGLONG t) {
  printf("%s utc_filetime=%llu\n",phase,t);
}
bool printHeldNames(HANDLE h){
  for(const auto style:{VOLUME_NAME_DOS,VOLUME_NAME_GUID,VOLUME_NAME_NT}){
    wchar_t path[2048]{};
    const auto n=GetFinalPathNameByHandleW(h,path,2048,FILE_NAME_NORMALIZED|style);
    if(!n || n>=2048) return false;
    printf("held_object_alias_style=%lu name=%ls\n",static_cast<unsigned long>(style),path);
  }
  return true;
}
constexpr GUID provider{0xa77c0203,0xe12f,0x482b,{0xb7,0xbf,0xbf,0x0f,0xde,0x66,0x17,0x01}};
GUID marker{}, session{};
std::wstring leaf_directory;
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
// Separate run approval must cover this temporary, process-local use of
// an already granted privilege. No account, group, or system right is changed.
struct AuditReadPrivilege {
  File token;
  TOKEN_PRIVILEGES previous{};
  bool changed{};
  bool enable(){
    token.h=INVALID_HANDLE_VALUE;
    HANDLE found{};
    if(!OpenProcessToken(GetCurrentProcess(),TOKEN_QUERY|TOKEN_ADJUST_PRIVILEGES,&found))return false;
    token.h=found;
    TOKEN_PRIVILEGES requested{};requested.PrivilegeCount=1;
    if(!LookupPrivilegeValueW(nullptr,L"SeSecurityPrivilege",&requested.Privileges[0].Luid))return false;
    requested.Privileges[0].Attributes=SE_PRIVILEGE_ENABLED;
    DWORD stored{};
    SetLastError(ERROR_SUCCESS);
    if(!AdjustTokenPrivileges(token.h,FALSE,&requested,sizeof previous,&previous,&stored))return false;
    const DWORD result=GetLastError();
    changed=previous.PrivilegeCount==1;
    return result==ERROR_SUCCESS && previous.PrivilegeCount<=1;
  }
  bool restore(){
    if(!changed)return true;
    SetLastError(ERROR_SUCCESS);
    if(!AdjustTokenPrivileges(token.h,FALSE,&previous,0,nullptr,nullptr) || GetLastError()!=ERROR_SUCCESS)
      return false;
    changed=false;
    return true;
  }
  ~AuditReadPrivilege(){ if(changed) restore(); }
};
// A separate SACL handle must resolve to the exact FileId we already hold.
bool inheritedWriteAudit(const std::wstring& path,const FILE_ID_INFO& expected) {
  AuditReadPrivilege privilege;
  if(!privilege.enable())return false;
  File audit;
  audit.h=CreateFileW(path.c_str(),ACCESS_SYSTEM_SECURITY|FILE_READ_ATTRIBUTES,
    FILE_SHARE_READ|FILE_SHARE_WRITE,nullptr,OPEN_EXISTING,FILE_FLAG_OPEN_REPARSE_POINT,nullptr);
  FILE_ID_INFO id{};LONGLONG size{};
  if(audit.h==INVALID_HANDLE_VALUE || !identify(audit.h,id,size) || memcmp(&id,&expected,sizeof id))
    return false;
  PACL sacl{};PSECURITY_DESCRIPTOR sd{};
  const auto status=GetSecurityInfo(audit.h,SE_FILE_OBJECT,SACL_SECURITY_INFORMATION,
    nullptr,nullptr,nullptr,&sacl,&sd);
  bool valid=false;
  if(status==ERROR_SUCCESS && sacl){
    BYTE world[SECURITY_MAX_SID_SIZE]{};DWORD worldSize=sizeof world;
    if(CreateWellKnownSid(WinWorldSid,nullptr,world,&worldSize)){
      for(DWORD i=0;i<sacl->AceCount;++i){
        void* raw{};
        if(!GetAce(sacl,i,&raw)) break;
        const auto h=static_cast<ACE_HEADER*>(raw);
        if(h->AceType!=SYSTEM_AUDIT_ACE_TYPE ||
           (h->AceFlags&(INHERITED_ACE|SUCCESSFUL_ACCESS_ACE_FLAG))!=(INHERITED_ACE|SUCCESSFUL_ACCESS_ACE_FLAG) ||
           (h->AceFlags&INHERIT_ONLY_ACE) || h->AceSize<offsetof(SYSTEM_AUDIT_ACE,SidStart)+worldSize)
          continue;
        const auto ace=static_cast<SYSTEM_AUDIT_ACE*>(raw);
        PSID sid=&ace->SidStart;
        if(IsValidSid(sid) && GetLengthSid(sid)==worldSize && EqualSid(sid,world) &&
           (ace->Mask & (FILE_WRITE_DATA|FILE_APPEND_DATA))==(FILE_WRITE_DATA|FILE_APPEND_DATA)){
          valid=true;break;
        }
      }
    }
  }
  if(sd) LocalFree(sd);
  const bool closed=audit.close();
  const bool restored=privilege.restore();
  return valid && closed && restored;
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
  dir.h=CreateFileW(leaf_directory.c_str(),FILE_READ_ATTRIBUTES,FILE_SHARE_READ,nullptr,OPEN_EXISTING,
                   FILE_FLAG_BACKUP_SEMANTICS|FILE_FLAG_OPEN_REPARSE_POINT,nullptr);
  FILE_ATTRIBUTE_TAG_INFO tag{};
  return dir.h!=INVALID_HANDLE_VALUE &&
         GetFileInformationByHandleEx(dir.h,FileAttributeTagInfo,&tag,sizeof tag) &&
         (tag.FileAttributes&FILE_ATTRIBUTE_DIRECTORY) && !(tag.FileAttributes&FILE_ATTRIBUTE_REPARSE_POINT);
}
// ControlTraceW is called only with the handle returned by this StartTraceW.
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
  v.p.LoggerNameOffset=offsetof(Props,name);
  v.p.LogFileNameOffset=offsetof(Props,file);
}
// Only drive-letter paths on a fixed local volume, with no reparse ancestors.
// The enclosing fixture must be access-controlled independently of this check.
bool fixture_directory_valid(const wchar_t* token,std::wstring& dir) {
  if(!token || wcslen(token)!=32) return false;
  for(unsigned i=0;i<32;++i){
    const wchar_t c=token[i];
    if(!((c>=L'0'&&c<=L'9')||(c>=L'a'&&c<=L'f'))) return false;
  }
  wchar_t cwd[1024]{};
  const DWORD len=GetCurrentDirectoryW(1024,cwd);
  if(len<3 || len>800 || !((cwd[0]>=L'A'&&cwd[0]<=L'Z')||(cwd[0]>=L'a'&&cwd[0]<=L'z')) ||
     cwd[1]!=L':' || cwd[2]!=L'\\') return false;
  std::wstring current(cwd);
  const std::wstring drive=current.substr(0,3);
  if(GetDriveTypeW(drive.c_str())!=DRIVE_FIXED || current==drive) return false;
  for(size_t at=3;at<current.size();){
    const auto end=current.find(L'\\',at);
    const auto prefix=current.substr(0,end);
    const DWORD a=GetFileAttributesW(prefix.c_str());
    if(a==INVALID_FILE_ATTRIBUTES || !(a&FILE_ATTRIBUTE_DIRECTORY) ||
       (a&FILE_ATTRIBUTE_REPARSE_POINT)) return false;
    if(end==std::wstring::npos) break;
    at=end+1;
  }
  dir=current+L"\\q03-seq-"+token;
  SetLastError(ERROR_SUCCESS);
  const DWORD attrs=GetFileAttributesW(dir.c_str());
  return attrs==INVALID_FILE_ATTRIBUTES && GetLastError()==ERROR_FILE_NOT_FOUND;
}
bool fixture_path(const wchar_t* token,std::wstring& file) {
  if(!fixture_directory_valid(token,leaf_directory))return false;
  // Atomic creation; a nonce never becomes reusable.
  if(!CreateDirectoryW(leaf_directory.c_str(),nullptr))return false;
  file=leaf_directory+L"\\probe.etl";
  SetLastError(ERROR_SUCCESS);
  const DWORD a=GetFileAttributesW(file.c_str());
  return a==INVALID_FILE_ATTRIBUTES && GetLastError()==ERROR_FILE_NOT_FOUND;
}
bool checked_deadline(const wchar_t* text, ULONGLONG& expiry) {
  if(!text || !*text || wcslen(text)>20)return false;
  for(const wchar_t* p=text;*p;++p){if(*p<L'0'||*p>L'9')return false;}
  wchar_t* end{};
  SetLastError(ERROR_SUCCESS);
  expiry=wcstoull(text,&end,10);
  const auto n=GetTickCount64();
  return end && !*end && expiry!=ULLONG_MAX && expiry>n && expiry-n<=10000;
}
int wmain(int argc,wchar_t** argv) {
  if(argc!=4)return 1;
  const bool inspect=wcscmp(argv[1],L"--no-effect-preflight")==0;
  if(!inspect && wcscmp(argv[1],L"--explicit-synthetic-file-writer-r3"))return 1;
  ULONGLONG deadline{};
  if(!checked_deadline(argv[3],deadline)){fprintf(stderr,"deadline_rejected_before_effects=1\n");return 27;}
  if(inspect){
    std::wstring candidate;
    if(!fixture_directory_valid(argv[2],candidate)){fprintf(stderr,"fixture_rejected_before_effects=1\n");return 3;}
    printf("preflight_only=1 deadline_domain=GetTickCount64 fixture_path_valid=1 etw_calls=0 file_effects=0\n");
    return 0;
  }
  // The switch is a guard, not authorization. Actual activation needs a separate approval.
  if(FAILED(CoCreateGuid(&session)) || FAILED(CoCreateGuid(&marker)))return 1;
  const auto expired=[deadline]() { return GetTickCount64()>=deadline; };
  wchar_t name[64]=L"DF-Q03-";
  if (!StringFromGUID2(session,name+7,57)) return 2;
  Props start{},baseline{},stop{}; init(start); init(baseline); init(stop);
  start.p.Wnode.ClientContext=1;
  start.p.LogFileMode=mode;
  start.p.BufferSize=16; start.p.MinimumBuffers=2; start.p.MaximumBuffers=4;
  start.p.MaximumFileSize=2;
  std::wstring target;
  if(expired() || !fixture_path(argv[2],target) || wcscpy_s(start.file,1025,target.c_str())) return 3;
  setvbuf(stdout,nullptr,_IONBF,0);
  File dir;
  if(!pinDirectory(dir)) { printf("HOLD directory last_error_snapshot=%lu\n",GetLastError()); return 17; }
  REGHANDLE reg{};
  if(expired()) return 27;
  ULONG e=EventRegister(&provider,nullptr,nullptr,&reg);
  printf("register=%lu\n",e); if(e) return 4;
  TRACEHANDLE trace{};
  if(expired()){ printf("unregister=%lu\n",EventUnregister(reg)); return 27; }
  printf("reserved_session_name=%ls\n",name);
  const auto startUtc=utcFileTime();
  printClock("before_start",startUtc);
  e=StartTraceW(&trace,name,&start.p);
  printf("start=%lu\n",e);
  if(e || !trace) { printf("unregister=%lu\n",EventUnregister(reg)); return 5; }
  // Exactly one fresh controller handle; one baseline before any enable/write.
  const auto queryIn=stamp();
  const ULONG queried=ControlTraceW(trace,nullptr,&baseline.p,EVENT_TRACE_CONTROL_QUERY);
  const auto queryOut=stamp();
  snapshot("baseline",queried,baseline,queryIn,queryOut);
  const auto& b=baseline.p;
  e=queried;
  if(!e && (!permittedDiagnosticMode(b.LogFileMode) || b.EnableFlags || !IsEqualGUID(b.Wnode.Guid,session) ||
      b.EventsLost || b.LogBuffersLost || b.RealTimeBuffersLost ||
      queryIn<=0 || queryOut<queryIn)) e=ERROR_INVALID_DATA;
  // Hold the actual file before emitting application data and across STOP.
  // Never create or replace an ETL file to make this check pass.
  File anchor;
  Pin before{};
  if(!e) {
    anchor.h=CreateFileW(target.c_str(),FILE_READ_ATTRIBUTES,FILE_SHARE_READ|FILE_SHARE_WRITE,
                          nullptr,OPEN_EXISTING,FILE_FLAG_OPEN_REPARSE_POINT,nullptr);
    if(anchor.h==INVALID_HANDLE_VALUE || pinIdentity(anchor.h,before) || !printHeldNames(anchor.h))
      e=ERROR_INVALID_DATA;
  }
  const bool inheritedAudit=!e && inheritedWriteAudit(target,before.id);
  if(!e && !inheritedAudit) e=ERROR_INVALID_SECURITY_DESCR;
  printf("pre_marker_verified_object_and_audit=%d logger_thread_hint=%llu\n",!e,
         static_cast<unsigned long long>(reinterpret_cast<ULONG_PTR>(b.LoggerThreadId)));
  // Never broaden or retry enable if PID-filter support/configuration fails.
  ULONG pid=GetCurrentProcessId();
  EVENT_FILTER_DESCRIPTOR pid_filter{};
  pid_filter.Ptr=reinterpret_cast<ULONGLONG>(&pid);
  pid_filter.Size=sizeof pid;
  pid_filter.Type=EVENT_FILTER_TYPE_PID;
  ENABLE_TRACE_PARAMETERS enable{};
  enable.Version=ENABLE_TRACE_PARAMETERS_VERSION_2;
  enable.EnableFilterDesc=&pid_filter;
  enable.FilterDescCount=1;
  if(!e && expired()) e=ERROR_TIMEOUT;
  if(!e) e=EnableTraceEx2(trace,&provider,EVENT_CONTROL_CODE_ENABLE_PROVIDER,TRACE_LEVEL_INFORMATION,1,0,3000,&enable);
  printf("baseline_and_enable_gate=%lu\n",e);
  if(!e && expired()) e=ERROR_TIMEOUT;
  LONGLONG wrote{};
  if(!e) {
    EVENT_DESCRIPTOR desc{}; desc.Id=1; desc.Level=TRACE_LEVEL_INFORMATION; desc.Keyword=1;
    EVENT_DATA_DESCRIPTOR data{};
    EventDataDescCreate(&data,&marker,sizeof marker);
    e=EventWrite(reg,&desc,1,&data); wrote=stamp(); printf("write=%lu qpc_end=%lld\n",e,wrote);
  }
  // One explicit same-session FLUSH, before the first file open. No
  // update, redirection or enum. A successful FLUSH is not custody evidence.
  Props flush{}; init(flush);
  LONGLONG flushIn{},flushOut{};
  if(!e && expired()) e=ERROR_TIMEOUT;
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
             slotted,nonempty,nonempty && !_wcsicmp(target.c_str(),flush.file));
      if(f.LogFileMode!=b.LogFileMode || f.EnableFlags || !IsEqualGUID(session,f.Wnode.Guid) ||
         f.BuffersWritten<b.BuffersWritten || f.LogBuffersLost || f.EventsLost ||
         f.RealTimeBuffersLost || flushIn<wrote || flushOut<flushIn) e=ERROR_INVALID_DATA;
    }
  }
  const auto pinIn=stamp();
  Pin beforeStop{};
  if(!e && (pinIdentity(anchor.h,beforeStop) || memcmp(&beforeStop.id,&before.id,sizeof before.id))) e=ERROR_INVALID_DATA;
  const auto pinOut=stamp();
  printf("pre_stop_gate_or_upstream_failure=%lu configured_base_only=1 qpc_begin=%lld qpc_end=%lld bytes=%lld\n",
         e,pinIn,pinOut,before.bytes);
  if(!e && expired()) e=ERROR_TIMEOUT;
  if(!e && (pinIn<flushOut || pinOut<pinIn)) e=ERROR_INVALID_DATA;
  const auto stopIn=stamp();
  // Sole STOP call site. Session name is deliberately not accepted as a fallback.
  const ULONG stopped=ControlTraceW(trace,nullptr,&stop.p,EVENT_TRACE_CONTROL_STOP);
  const auto stopOut=stamp();
  const auto stopUtc=utcFileTime();
  printClock("after_stop",stopUtc);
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
  if(p.LogFileMode!=b.LogFileMode || p.EnableFlags || !IsEqualGUID(session,p.Wnode.Guid) ||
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
  log.LogFileName=target.data();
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
  const auto diagnostic=diag::classify(mode,queried,b.LogFileMode,stopped,p.LogFileMode,h.LogFileMode,
     !startUtc || stopUtc<=startUtc || stopUtc-startUtc>100000000ULL);
  if(diagnostic==diag::observation::hold) return 26;
  if(diagnostic==diag::observation::shutdown_annotation_not_qualified){
    printf("diagnostic_shutdown_annotation=1 e2_adjudicator_called=0 independent_observer=0 independent_escrow=0 writer_attribution=UNVERIFIED\n");
    return 0;
  }
  // Reuse the pinned strict sequential QUERY/STOP join. UUID bytes below
  // are diagnostic scope labels only, not independent identity attestations.
  namespace e2 = df6::q03_file_e2_controller;
  e2::scope scope{};
  std::memcpy(scope.attempt.data(),&marker,sizeof marker);
  std::memcpy(scope.generation.data(),&session,sizeof session);
  std::memcpy(scope.session.data(),&session,sizeof session);
  if(queryIn<=0 || queryOut<=queryIn || stopIn<queryOut || stopOut<=stopIn)
    return 25;
  scope.begin=static_cast<e2::tick>(queryIn);
  scope.end=static_cast<e2::tick>(stopOut);
  e2::sequential_join_once join(scope);
  std::array<BYTE,120> baseline_bytes{},stop_bytes{};
  std::array<BYTE,280> header_bytes{};
  std::memcpy(baseline_bytes.data(),&b,baseline_bytes.size());
  std::memcpy(stop_bytes.data(),&p,stop_bytes.size());
  std::memcpy(header_bytes.data(),&h,header_bytes.size());
  e2::notes observed{};
  if(!join.take_query_result(scope,EVENT_TRACE_CONTROL_QUERY,queried,
          static_cast<e2::tick>(queryIn),static_cast<e2::tick>(queryOut),baseline_bytes) ||
     join.take_stop_result(scope,EVENT_TRACE_CONTROL_STOP,stopped,
          static_cast<e2::tick>(stopIn),static_cast<e2::tick>(stopOut),
          stop_bytes,header_bytes,observed)!=e2::outcome::observed_only_not_sealed) return 25;
  // Header total never substitutes for the actual LogBuffersLost pair.
  if(h.LogFileMode!=mode || p.RealTimeBuffersLost || h.EventsLost!=p.EventsLost ||
     h.BuffersLost!=p.LogBuffersLost || !p.BuffersWritten || p.BuffersWritten!=h.BuffersWritten) return 13;
  if(p.EventsLost || p.LogBuffersLost) return 22; // preserve unexpected-loss diagnostic only
  printf("writer_attribution=UNVERIFIED file_loss_positive=0 original_hold=1 independent_observer=0 consumer_path_only=1 independent_escrow=0\n");
  return 0;
}
