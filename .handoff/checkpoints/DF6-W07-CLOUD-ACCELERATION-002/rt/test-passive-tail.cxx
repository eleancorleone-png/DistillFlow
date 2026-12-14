#define NOMINMAX
#include "callback-tail-win.h"
#include <cstdlib>
#include <iostream>
#include <initializer_list>
#include <limits>

namespace {
using namespace df::rt;
constexpr GUID provider{0x12345678,0x1234,0x1234,{0x12,0x34,0x12,0x34,0x56,0x78,0x9a,0xbc}};
constexpr GUID session{0x22345678,0x1234,0x1234,{0x12,0x34,0x12,0x34,0x56,0x78,0x9a,0xbc}};
constexpr auto max64=(std::numeric_limits<std::uint64_t>::max)();
constexpr ListenerPin same{session,max64,9};
enum Mode { empty_tail, sealed_tail, unsealed_tail, foreign_witness, no_witness,
            divergent_witness, queue_drop, foreign_binding };
void check(bool result,int code) { if(!result) std::exit(code); }

struct TraceFixture {
    BoundTailCallbacks callback{};
    EVENT_TRACE_LOGFILEW log{};
    HANDLE before_stop{}, after_stop{};
    Mode mode{};
    void event(USHORT id) noexcept {
        EVENT_RECORD record{};
        record.UserContext=log.Context;
        record.EventHeader.ProviderId=provider;
        record.EventHeader.EventDescriptor.Id=id;
        record.EventHeader.EventDescriptor.Version=1;
        log.EventRecordCallback(&record);
    }
};
DWORD WINAPI consume_fixture(void* opaque) noexcept {
    auto& o=*static_cast<TraceFixture*>(opaque);
    o.event(1); o.event(2);
    if (!o.log.BufferCallback(&o.log) || !SetEvent(o.before_stop)) return ERROR_CANCELLED;
    if (WaitForSingleObject(o.after_stop,5000)!=WAIT_OBJECT_0) return ERROR_TIMEOUT;
    if (o.mode==sealed_tail || o.mode==unsealed_tail) {
        o.event(2);
        if (o.mode==sealed_tail && !o.log.BufferCallback(&o.log)) return ERROR_CANCELLED;
    }
    return ERROR_SUCCESS;
}
struct Witness final : IndependentTailReader {
    std::optional<TailWitness> held;
    unsigned reads{};
    std::optional<TailWitness> read(const ListenerPin&) noexcept override {
        ++reads;
        return held;
    }
};
struct Closer final : ConsumerClose {
    unsigned closes{};
    DWORD close(const ListenerPin& p) noexcept override {
        ++closes;
        return same_listener(same,p)? ERROR_SUCCESS:ERROR_INVALID_HANDLE;
    }
};
struct Terminal final : TerminalSink {
    Closer& handle;
    unsigned sends{};
    std::string frame;
    explicit Terminal(Closer& c) noexcept : handle(c) {}
    bool publish(TerminalCandidate value) noexcept override {
        ++sends;
        if (handle.closes!=1 || !same_listener(same,value.listener) ||
            value.stop.realtime_lost!=3 || value.stop.file_lost!=0) return false;
        frame=std::move(value.frame);
        return true;
    }
};
std::string run(Mode mode) {
    TraceFixture f{};
    f.mode=mode;
    wchar_t name[]=L"DF_W07_RT_ISOLATED_TAIL";
    auto configured=same;
    if(mode==foreign_binding) ++configured.attempt;
    check(f.callback.configure(f.log,name,provider,configured,1,1),1);
    f.before_stop=CreateEventW(nullptr,TRUE,FALSE,nullptr);
    f.after_stop=CreateEventW(nullptr,TRUE,FALSE,nullptr);
    check(f.before_stop&&f.after_stop,2);
    DWORD id{};
    const auto worker=CreateThread(nullptr,0,consume_fixture,&f,0,&id);
    check(worker && WaitForSingleObject(f.before_stop,5000)==WAIT_OBJECT_0,3);
    Witness witness;
    // Test witness follows the given schedule independently, not recorder data.
    const bool extra=(mode==sealed_tail || mode==unsealed_tail);
    const std::uint64_t count=extra?3u:2u;
    if(mode!=no_witness)
        witness.held=TailWitness{same,{count,mode==sealed_tail?2u:1u,
               mode==divergent_witness?1u:count,id,false},mode==queue_drop?1u:0u};
    if(mode==foreign_witness) ++witness.held->listener.attempt;
    JoinedTailGate gate(f.callback,witness);
    Closer close;
    Terminal out(close);
    const RetainedWorkerPin wp{provider,session,max64,1,1,f.log.Context};
    TerminalLifecycle life(same,{2,0,1},worker,id,wp,f.callback.context(),close,out,&gate);
    check(life.stop_enter(same,true)==TerminalState::awaiting_stop &&
        life.stop_return(same,ERROR_SUCCESS,{3,0,1})==TerminalState::awaiting_worker &&
        life.poll()==TerminalState::awaiting_worker && witness.reads==0,4);
    check(SetEvent(f.after_stop)!=0 && WaitForSingleObject(worker,5000)==WAIT_OBJECT_0,5);
    check(life.process_return(same,ERROR_SUCCESS)==TerminalState::awaiting_worker,6);
    const bool good=(mode==empty_tail || mode==sealed_tail);
    check(life.poll()==(good?TerminalState::published_candidate:TerminalState::held) &&
          life.poll()==TerminalState::consumed,7);
    check(close.closes==(good?1u:0u) && out.sends==(good?1u:0u) &&
          witness.reads==((mode==unsealed_tail||mode==foreign_binding)?0u:1u),8);
    check(CloseHandle(worker)!=0 && CloseHandle(f.before_stop)!=0 && CloseHandle(f.after_stop)!=0,9);
    return out.frame;
}
}
int main(){
    auto frame=run(empty_tail);
    check(!run(sealed_tail).empty(),10);
    for(auto mode:{unsealed_tail,foreign_witness,no_witness,divergent_witness,queue_drop,foreign_binding}) run(mode);
    std::cout<<frame;
}
