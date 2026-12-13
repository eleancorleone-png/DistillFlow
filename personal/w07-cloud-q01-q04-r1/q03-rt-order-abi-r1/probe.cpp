// Q03 RT raw output + callback boundary adapter, synthetic ABI tests only.
// No new ETW session, file access, payload collection, identity or positive-loss assertion.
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
#ifdef _WIN32
#define NOMINMAX
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <evntrace.h>
#include <evntcons.h>
using Props=EVENT_TRACE_PROPERTIES;
using Ch=WCHAR;
using Event=EVENT_RECORD;
using Buf=EVENT_TRACE_LOGFILEW;
using Ret=ULONG;
static_assert(EVENT_TRACE_REAL_TIME_MODE==0x100);
static_assert(sizeof(Ch)==2 && sizeof(ULONG)==4 && sizeof(void*)==8);
#else
// Linux fixtures exercise behavior only. NOT Windows layout or ETW.
#define WINAPI
using Ch=char16_t;
using Ret=U;
struct Props { struct { U BufferSize; } Wnode; U LogFileMode,LogFileNameOffset,LoggerNameOffset; };
struct Event {void* UserContext;};
struct Buf {void* Context; Ch* LogFileName;};
#endif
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
struct Row {Stage kind; U status;};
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
   rows[i]={k,code};
 }
 // Hook the fixture-specific record handler here; never treat metadata as
 // authenticated markers. This sample measures boundaries ONLY, not payloads.
 static void WINAPI event_cb(Event* e) noexcept {
   auto& t=*static_cast<Trace*>(e->UserContext);
   t.put(EVENT_IN);
   t.put(EVENT_OUT);
 }
 static Ret WINAPI buffer_cb(Buf* b) noexcept {
   auto& t=*static_cast<Trace*>(b->Context);
   t.put(BUFFER_IN);
   // Consumer's LogFileName pointer and controller's offset are separate.
   t.put(BUFFER_OUT,b->LogFileName?1u:0u);
   return 1;
 }
 bool order_only() const {
   U n=count.load();
   if(bad.load() || n<9 || n>64 || rows[0].kind!=PROCESS_ENTER || rows[0].status) return false;
   bool evt=false,buf=false,in=false,out=false,ret=false;
   int active=0;
   for(U i=1;i<n;i++){
     if(rows[i].status) return false;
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

#define TEST(cond) do{if(!(cond)){std::printf("failed_line=%d\n",__LINE__);return 1;}++passed;}while(0)
int main() {
 using namespace q03;
 int passed=0;
 Block b{};
 b.p.Wnode.BufferSize=sizeof b; b.p.LoggerNameOffset=offsetof(Block,logger);
 b.p.LogFileMode=RT; b.p.LogFileNameOffset=0;
 const auto read=[&](){return snapshot(0,0,slot,b);};
 TEST(read().raw_match());
 b.p.LogFileMode=0x400100;
 TEST(!read().raw_match() && read().mode_out==0x400100 && read().off_in==slot);
 b.p.LogFileNameOffset=slot;
 const auto s=read();
 TEST(s.target==EmptySlot && s.off_out==slot && !s.raw_match());
 b.p.LogFileMode=RT;
 TEST(!read().raw_match());
 b.file[0]='x'; TEST(read().target==Named && !read().raw_match());
 for(auto& x:b.file)x='x';
 TEST(read().target==Invalid);
 b.p.LogFileNameOffset=slot+1;TEST(read().target==Invalid);
 b.p.LogFileNameOffset=0xffffffffu;TEST(read().target==Invalid);
 b.p.LogFileNameOffset=0;
 TEST(!snapshot(234,0,slot,b).raw_match());
 b.p.Wnode.BufferSize=sizeof b+1; TEST(read().target==Invalid);
 const auto feed=[](Trace& t,bool named=false){
   Event e{};Buf v{};Ch name[2]={'x',0};
   e.UserContext=&t;v.Context=&t;
   if(named)v.LogFileName=name;
   t.put(PROCESS_ENTER);
#ifdef _WIN32
   v.ProcessTraceMode=PROCESS_TRACE_MODE_REAL_TIME|PROCESS_TRACE_MODE_EVENT_RECORD;
   v.EventRecordCallback=&Trace::event_cb;v.BufferCallback=&Trace::buffer_cb;
   v.EventRecordCallback(&e);if(!v.BufferCallback(&v))t.bad=true;
#else
   Trace::event_cb(&e);Trace::buffer_cb(&v);
#endif
 };
 const auto end=[](Trace& t){t.put(STOP_ENTER);t.put(STOP_OK);t.put(PROCESS_RETURN);t.put(CLOSE_RETURN);};
 Trace a;feed(a);end(a); TEST(a.order_only());
 Trace z;feed(z);z.put(STOP_ENTER);z.put(PROCESS_RETURN);z.put(STOP_OK);z.put(CLOSE_RETURN); TEST(z.order_only());
 Trace q;feed(q,true);end(q); TEST(!q.order_only());
 Trace e;feed(e);e.rows[2].kind=EVENT_IN;end(e);TEST(!e.order_only());
 Trace f;feed(f);f.rows[4].kind=STOP_ENTER;end(f);TEST(!f.order_only());
 Trace g;feed(g);g.put(PROCESS_RETURN);g.put(STOP_ENTER);g.put(STOP_OK);g.put(CLOSE_RETURN);TEST(!g.order_only());
 Trace h;feed(h);h.put(STOP_ENTER);h.put(STOP_OK);h.put(CLOSE_RETURN);h.put(PROCESS_RETURN);TEST(!h.order_only());
 Trace j;feed(j);j.put(STOP_ENTER);j.put(EVENT_IN);j.put(PROCESS_RETURN);j.put(EVENT_OUT);j.put(STOP_OK);j.put(CLOSE_RETURN);TEST(!j.order_only());
 Trace k;feed(k);k.put(STOP_ENTER);k.put(STOP_OK);k.put(PROCESS_RETURN,1223);k.put(CLOSE_RETURN);TEST(!k.order_only());
 Trace m;feed(m);end(m);for(int i=0;i<65;i++)m.put(EVENT_IN);TEST(m.bad && !m.order_only());
#ifdef _WIN32
 std::printf("windows_sdk=1 props_size=%zu offset_field=%zu mode_field=%zu\n",sizeof(Props),offsetof(Props,LogFileNameOffset),offsetof(Props,LogFileMode));
#else
 std::puts("windows_sdk=0 linux_projection=1");
#endif
 std::printf("synthetic=1 returned_mode=%u input_offset=%u output_offset=%u empty_slot=%d strict_match=%d\n",s.mode_out,s.off_in,s.off_out,s.target==EmptySlot,s.raw_match());
 std::printf("checks=%d etw_run=0 independent_witness=0 qualified=0\n",passed);
 return 0;
}
