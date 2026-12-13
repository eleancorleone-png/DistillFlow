// https://learn.microsoft.com/en-us/windows/win32/api/evntrace/ns-evntrace-event_trace_properties
// https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nf-evntrace-controltracew
// https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nc-evntrace-pevent_trace_buffer_callbackw
// https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nc-evntrace-pevent_record_callback
// https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nf-evntrace-processtrace
#include <cstdint>
#include <cstdio>
#include <cstddef>
#include <atomic>
using U=std::uint32_t;
#define _WIN32_WINNT 0x0A00
#define NOMINMAX
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <evntrace.h>
#include <evntcons.h>
#include <evntprov.h>
#include <objbase.h>
#include <cstring>
#include <cstdlib>
using Props=EVENT_TRACE_PROPERTIES;
using Ch=WCHAR;
using Event=EVENT_RECORD;
using Buf=EVENT_TRACE_LOGFILEW;
using Ret=ULONG;
static_assert(EVENT_TRACE_REAL_TIME_MODE==0x100);
static_assert(sizeof(Ch)==2 && sizeof(ULONG)==4 && sizeof(void*)==8);
namespace q03 {
constexpr U RT=0x100;
struct Block { Props p; Ch logger[1025],file[1025]; };
constexpr U slot=offsetof(Block,file);
// For this fixed, complete, non-aliased Block only. Save input mode and offset
// before ControlTraceW overwrites the in/out properties. Never export file names.
// Zero offset is a raw field, not proof of independent target provenance.
// A nonzero offset into zeroed space is NOT normalized to no target.
enum Target {Invalid,NoOffset,EmptySlot,Named};
struct Snap {
 U status,mode_in,off_in,size_out,mode_out,off_out; Target target;
 bool raw_match() const {return !status && mode_out==RT && !off_out && target==NoOffset;}
};
Snap snapshot(U code,U mode_in,U off_in,const Block& b) {
 const auto& p=b.p;
 Snap s{code,mode_in,off_in,p.Wnode.BufferSize,p.LogFileMode,p.LogFileNameOffset,Invalid};
 if(code || s.size_out!=sizeof b || p.LoggerNameOffset!=offsetof(Block,logger)) return s;
 if(!s.off_out) s.target=NoOffset;
 else if(s.off_out==slot) {
   for(const auto ch:b.file) if(ch==0) {s.target=b.file[0]?Named:EmptySlot;break;}
 }
 return s;
}
enum Stage {PROCESS_ENTER,EVENT_IN,EVENT_OUT,BUFFER_IN,BUFFER_OUT,STOP_ENTER,STOP_OK,PROCESS_RETURN,CLOSE_RETURN};
LONGLONG now() {
 LARGE_INTEGER v{};
 return QueryPerformanceCounter(&v)?v.QuadPart:0;
}
struct Row {Stage kind; U status; LONGLONG tick;};
struct Trace {
 // One attempt per instance; read only after all writers and callbacks join.
 // Ordinals describe local instrumentation, not kernel timestamps. OUT is the
 // last hook before return, not proof that ETW regained control. All rows must
 // be retained; no wraparound, no allocations. Invalid input holds permanently.
 Row rows[64]{};
 std::atomic<U> count{0};
 std::atomic<bool> bad{false};
 void put(Stage k,U code=0) noexcept {
   if(bad.load())return;
   U i=count.fetch_add(1);
   if(i>=64) {bad.store(true);return;}
   rows[i]={k,code,now()};
 }
 bool order_only() const {
   U n=count.load();
   if(bad.load() || rows[0].tick<=0 || n<9 || n>64 || rows[0].kind!=PROCESS_ENTER || rows[0].status) return false;
   bool evt=false,buf=false,in=false,out=false,ret=false;
   int active=0;
   for(U i=1;i<n;i++){
     if(rows[i].status || rows[i].tick<=0 || rows[i].tick<rows[i-1].tick) return false;
     switch(rows[i].kind) {
       case EVENT_IN: if(active || ret)return false; active=1;break;
       case EVENT_OUT: if(active!=1)return false;active=0;evt=true;break;
       case BUFFER_IN: if(active || ret)return false;active=2;break;
       case BUFFER_OUT: if(active!=2)return false;active=0;buf=true;break;
       case STOP_ENTER: if(in || !evt || !buf)return false;in=true;break;
       case STOP_OK: if(!in || out)return false;out=true;break;
       case PROCESS_RETURN: if(!in || ret || active)return false;ret=true;break;
       case CLOSE_RETURN: return out && ret && i+1==n;
       default: return false;
     }
   }
   return false;
 }
};
} // namespace q03

// Hosted fixture only, not a qualification join. No payload/path output.
using namespace q03;
Trace journal{};
GUID provider{},marker{},session{};
wchar_t name[]=L"DF6-Q03-RT-Observed-Cloud-R1";
HANDLE received{};
TRACEHANDLE reader=INVALID_PROCESSTRACE_HANDLE;
std::atomic<ULONG> seen{0},exact{0},buffers{0},other{0},nonNullName{0},processed{ERROR_IO_PENDING};
std::atomic<LONGLONG> matchedAt{0},returnedAt{0};
void WINAPI consume(PEVENT_RECORD r) {
 if(!r || r->UserContext!=&journal) {journal.bad=true;return;}
 const auto& h=r->EventHeader;
 // Other records, including ETW metadata, cannot count as the fixture.
 if(!IsEqualGUID(h.ProviderId,provider)){++other;return;}
 journal.put(EVENT_IN);
 ++seen;
 const bool match=h.ProcessId==GetCurrentProcessId() && h.EventDescriptor.Id==1 &&
     r->UserDataLength==sizeof marker && r->UserData && !memcmp(r->UserData,&marker,sizeof marker);
 if(match){++exact;matchedAt=now();}
 journal.put(EVENT_OUT,match?0u:1u);
}
ULONG WINAPI onBuffer(PEVENT_TRACE_LOGFILEW l) {
 if(!l || l->Context!=&journal) {journal.bad=true;return TRUE;}
 journal.put(BUFFER_IN);
 ++buffers;
 if(l->LogFileName) ++nonNullName;
 journal.put(BUFFER_OUT,l->LogFileName?1u:0u);
 // Local callback hooks are not proof that kernel code has regained control.
 if(exact.load()==1 && !SetEvent(received)) journal.bad=true;
 return TRUE;
}
DWORD WINAPI pump(void*) {
 journal.put(PROCESS_ENTER);
 const ULONG result=ProcessTrace(&reader,1,nullptr,nullptr);
 returnedAt=now();
 journal.put(PROCESS_RETURN,result);
 processed=result;
 return 0;
}
void init(Block& v) {
 v.p.Wnode.BufferSize=sizeof v;
 v.p.Wnode.Flags=WNODE_FLAG_TRACED_GUID;
 v.p.Wnode.Guid=session;
 v.p.LoggerNameOffset=offsetof(Block,logger);
 v.p.LogFileNameOffset=slot;
}
// Preserve the ABI snapshot even if the OS returned a different bounded
// slot. This second classification is diagnostic only; never a strict match.
Target rawTarget(U code,const Block& v) {
 const auto& p=v.p;
 const U used=p.Wnode.BufferSize,a=p.LoggerNameOffset,o=p.LogFileNameOffset;
 if(code || used<sizeof(Props) || used>sizeof(Block) || a<sizeof(Props) ||
    a%2 || a>used-2 || (o && (o%2 || o<=a || o>used-2)))return Invalid;
 const auto firstNul=[&](U begin,U end)->U {
   for(U j=begin;j+2<=end;j+=2) {
     Ch ch{};
     std::memcpy(&ch,reinterpret_cast<const unsigned char*>(&v)+j,2);
     if(!ch)return j;
   }
   return 0;
 };
 if(!firstNul(a,o?o:used))return Invalid;
 if(!o)return NoOffset;
 const U last=firstNul(o,used);
 return !last ? Invalid : last==o ? EmptySlot : Named;
}
void describe(const char* phase,const Snap& s,const Block& b) {
 const char* tag[]={"invalid_or_unknown","zero_offset","empty_slot","named"};
 std::printf("%s code=%u in_mode=%u in_offset=%u size_out=%u logger_offset=%lu out_mode=%u out_offset=%u target=%s abi_slot=%s strict_fields=%d events_lost=%lu file_lost=%lu rt_lost=%lu guid_unchanged=%d\n",
  phase,s.status,s.mode_in,s.off_in,s.size_out,b.p.LoggerNameOffset,s.mode_out,s.off_out,tag[rawTarget(s.status,b)],tag[s.target],s.raw_match(),
  b.p.EventsLost,b.p.LogBuffersLost,b.p.RealTimeBuffersLost,!!IsEqualGUID(b.p.Wnode.Guid,session));
}
void dump() {
 const char* labels[]={"PROCESS_ENTER","EVENT_IN","EVENT_OUT","BUFFER_IN","BUFFER_OUT","STOP_ENTER","STOP_RETURN","PROCESS_RETURN","CLOSE_RETURN"};
 for(U i=0;i<journal.count.load() && i<64;++i) {
  auto& r=journal.rows[i];
  std::printf("ordinal=%u phase=%s local_status=%u qpc=%lld\n",i+1,labels[r.kind],r.status,r.tick);
 }
 std::printf("journal_bad=%d order_only=%d nonnull_consumer_file=%lu other_callbacks=%lu\n",
   journal.bad.load(),journal.order_only(),nonNullName.load(),other.load());
}
bool clean(const EVENT_TRACE_PROPERTIES& p) {
  return IsEqualGUID(p.Wnode.Guid,session) && (p.LogFileMode&EVENT_TRACE_REAL_TIME_MODE) &&
    !p.EnableFlags && !p.LogBuffersLost && !p.EventsLost && !p.RealTimeBuffersLost;
}
// Four unnamed fixed signal slots with a single monitor. The two ACK
// events are acknowledgements only, not authority to execute anything else.
int wmain(int argc,wchar_t** argv) {
  if(argc!=5) return 31;
  setvbuf(stdout,nullptr,_IONBF,0);
  const auto handle=[&](int i){return reinterpret_cast<HANDLE>(_wcstoui64(argv[i],nullptr,10));};
  HANDLE bound=handle(1),observed=handle(2),ack=handle(3),stopSignal=handle(4);
  if(!bound || !observed || !ack || !stopSignal) return 32;
  DWORD boundWait=WAIT_FAILED,seenWait=WAIT_FAILED;
  LONGLONG seenSignal{},ackSeen{};
  if (FAILED(CoCreateGuid(&provider)) || FAILED(CoCreateGuid(&session)) || FAILED(CoCreateGuid(&marker))) return 1;
  Block start{},before{},stop{},after{}; init(start); init(before); init(stop); init(after);
  start.p.Wnode.ClientContext=1;
  start.p.LogFileNameOffset=0;
  before.p.LogFileNameOffset=0; // Preserve raw return; change only QUERY input.
  stop.p.LogFileNameOffset=0;   // Preserve raw return; change only STOP input.
  start.p.LogFileMode=EVENT_TRACE_REAL_TIME_MODE;
  start.p.BufferSize=16; start.p.FlushTimer=1;
  received=CreateEventW(nullptr,TRUE,FALSE,nullptr);
  if(!received) return 2;
  REGHANDLE reg{};
  ULONG e=EventRegister(&provider,nullptr,nullptr,&reg);
  printf("register=%lu\n",e);
  if(e) { CloseHandle(received); return 3; }
  TRACEHANDLE trace{};
  const U queryMode=before.p.LogFileMode,queryOffset=before.p.LogFileNameOffset;
  const U stopMode=stop.p.LogFileMode,stopOffset=stop.p.LogFileNameOffset;
  printf("request_mode=%lu request_offset=%lu guid_prefilled=1\n",start.p.LogFileMode,start.p.LogFileNameOffset);
  e=StartTraceW(&trace,name,&start.p);
  printf("start=%lu\n",e);
  if(e) { printf("unregister=%lu\n",EventUnregister(reg)); CloseHandle(received); return 4; }
  // No early return while the newly created session is live. Never stop by name.
  HANDLE worker{};
  EVENT_TRACE_LOGFILEW log{};
  DWORD got=WAIT_FAILED;
  Snap query{};
  do {
    e=ControlTraceW(trace,nullptr,&before.p,EVENT_TRACE_CONTROL_QUERY);
    query=snapshot(e,queryMode,queryOffset,before);
    describe("query",query,before);
    // Fixture admission only, never normalize either raw mode or the filename offset.
    // A nonzero empty output slot is not a named target and still fails strict_fields.
    const auto target=rawTarget(e,before);
    if(e || !clean(before.p) || target==Named || target==Invalid ||
       (query.mode_out!=RT && query.mode_out!=0x00400100u)) break;
    log.LoggerName=name; log.Context=&journal;
    log.ProcessTraceMode=PROCESS_TRACE_MODE_REAL_TIME|PROCESS_TRACE_MODE_EVENT_RECORD;
    log.EventRecordCallback=consume; log.BufferCallback=onBuffer;
    reader=OpenTraceW(&log);
    if(reader==INVALID_PROCESSTRACE_HANDLE) { printf("open_error=%lu\n",GetLastError()); break; }
    worker=CreateThread(nullptr,0,pump,nullptr,0,nullptr);
    if(!worker) { printf("thread_error=%lu\n",GetLastError()); break; }
    // Consumer thread belongs to this controller. Parent limits the observer
    // to wait/query on those two kernel objects and the fixed signal slots.
    printf("bind_tid=%lu\n",GetThreadId(worker));
    boundWait=WaitForSingleObject(bound,8000);
    if(boundWait!=WAIT_OBJECT_0) break;
    e=EnableTraceEx2(trace,&provider,EVENT_CONTROL_CODE_ENABLE_PROVIDER,TRACE_LEVEL_INFORMATION,1,0,3000,nullptr);
    printf("enable=%lu\n",e);
    if(e) break;
    EVENT_DESCRIPTOR desc{}; desc.Id=1; desc.Level=TRACE_LEVEL_INFORMATION; desc.Keyword=1;
    EVENT_DATA_DESCRIPTOR data{};
    EventDataDescCreate(&data,&marker,sizeof marker);
    e=EventWrite(reg,&desc,1,&data); printf("write=%lu\n",e);
    if(e) break;
    got=WaitForSingleObject(received,8000);
    if(got!=WAIT_OBJECT_0) break;
    seenSignal=now();
    if(!SetEvent(observed)) break;
    seenWait=WaitForSingleObject(ack,6000);
    ackSeen=now();
  } while(false);
  journal.put(STOP_ENTER);
  const LONGLONG begin=now();
  const ULONG stopped=ControlTraceW(trace,nullptr,&stop.p,EVENT_TRACE_CONTROL_STOP);
  const LONGLONG end=now();
  journal.put(STOP_OK,stopped);
  const bool stopSent=!!SetEvent(stopSignal);
  const auto terminal=snapshot(stopped,stopMode,stopOffset,stop);
  describe("stop_props",terminal,stop);
  const ULONG removed=EventUnregister(reg);
  const DWORD wait=worker ? WaitForSingleObject(worker,12000) : WAIT_FAILED;
  const ULONG closed=reader==INVALID_PROCESSTRACE_HANDLE ? ERROR_INVALID_HANDLE : CloseTrace(reader);
  journal.put(CLOSE_RETURN,closed);
  // A timeout is permanently inconclusive even if teardown then succeeds.
  const bool joined=worker && (wait==WAIT_OBJECT_0 || WaitForSingleObject(worker,3000)==WAIT_OBJECT_0);
  const ULONG absence=ControlTraceW(0,name,&after.p,EVENT_TRACE_CONTROL_QUERY);
  printf("stop=%lu unregister=%lu wait=%lu close=%lu joined=%d absence_query=%lu absent=%d\n",
    stopped,removed,wait,closed,joined,absence,absence==ERROR_WMI_INSTANCE_NOT_FOUND);
  if(worker && !joined) { fflush(stdout); ExitProcess(5); }
  dump();
  const bool workerClosed=!worker || CloseHandle(worker);
  const bool closedBound=!!CloseHandle(bound),closedObserved=!!CloseHandle(observed),
             closedAck=!!CloseHandle(ack),closedStop=!!CloseHandle(stopSignal);
  const bool cleanHandles=CloseHandle(received) && workerClosed && closedBound &&
                          closedObserved && closedAck && closedStop;
  printf("bound_wait=%lu seen_wait=%lu stop_signal=%d qpc_signal=%lld qpc_ack_seen=%lld\n",
    boundWait,seenWait,stopSent,seenSignal,ackSeen);
  if(boundWait!=WAIT_OBJECT_0 || seenWait!=WAIT_OBJECT_0 || !stopSent ||
     seenSignal<=0 || ackSeen<seenSignal || begin<ackSeen) return 33;
  const auto& p=stop.p;
  printf("stop_mode=%lu guid_unchanged=%d events_lost=%lu file_lost=%lu rt_lost=%lu buffers_written=%lu\n",
    p.LogFileMode,!!IsEqualGUID(p.Wnode.Guid,session),p.EventsLost,p.LogBuffersLost,p.RealTimeBuffersLost,p.BuffersWritten);
  printf("callback_wait=%lu process=%lu seen=%lu exact=%lu buffer_callbacks=%lu\n",
    got,processed.load(),seen.load(),exact.load(),buffers.load());
  printf("qpc_callback=%lld qpc_stop_begin=%lld qpc_stop_end=%lld qpc_return=%lld return_later_than_stop_ack_by_gt1=%d\n",
    matchedAt.load(),begin,end,returnedAt.load(),returnedAt.load()>end+1);
  if(!cleanHandles || stopped || removed || absence!=ERROR_WMI_INSTANCE_NOT_FOUND || closed ||
     !joined || wait!=WAIT_OBJECT_0 || processed.load() || got!=WAIT_OBJECT_0 || e) return 6;
  if(!clean(before.p) || !clean(p) || seen.load()!=1 || exact.load()!=1 || !buffers.load()) return 7;
  // ProcessTrace may return during the STOP call. Report actual ordering, not an inferred STOP-ack order.
  if(matchedAt.load()<=0 || matchedAt.load()+1>=begin || end<=begin || returnedAt.load()<=begin+1) return 8;
  if(!journal.order_only() || terminal.mode_out!=query.mode_out || rawTarget(stopped,stop)==Invalid || rawTarget(stopped,stop)==Named) return 9;
  printf("rt_delta=%lu strict_pair=%d qualified=0 observer=unverified\n",
   p.RealTimeBuffersLost-before.p.RealTimeBuffersLost,query.raw_match() && terminal.raw_match());
  return 0;
}
