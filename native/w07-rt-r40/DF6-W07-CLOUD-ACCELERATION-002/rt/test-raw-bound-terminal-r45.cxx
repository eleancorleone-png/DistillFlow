#include "raw-bound-terminal-r45.h"
#include "owned-listener-win.h"
#include <cstdlib>
#include <iostream>

#ifdef _WIN32
namespace {
using namespace df::rt;
using namespace df::rt::r40;
using namespace df::rt::r45;


constexpr GUID provider{0x12345678,0x1234,0x1234,{0x12,0x34,0x12,0x34,0x56,0x78,0x9a,0xbc}};
constexpr GUID session{0x22345678,0x1234,0x1234,{0x12,0x34,0x12,0x34,0x56,0x78,0x9a,0xbc}};
constexpr ListenerPin pin{session,31,42};
void require(bool condition,int at) {
    if (!condition) { std::cerr<<"R45 case rejected at "<<at<<'\n'; std::exit(at); }
}
Block block(U mode,U rt,U events) {
    Block b{};
    b.p.Wnode.BufferSize=static_cast<ULONG>(sizeof b);
    b.p.Wnode.Guid=session;
    b.p.LoggerNameOffset=static_cast<ULONG>(offsetof(Block,logger));
    b.p.LogFileMode=mode;
    b.p.RealTimeBuffersLost=rt;
    b.p.EventsLost=events;
    return b;
}
struct Witness final : ReturnTap, IndependentTailReader {
    CallbackTail tail{};
    bool observed(char kind,DWORD worker_id) noexcept override {
        if (tail.callback_thread && tail.callback_thread!=worker_id) return false;
        tail.callback_thread=worker_id;
        if (kind=='B') {
            ++tail.buffer_returns; tail.events_at_last_buffer=tail.event_returns;
        } else if (kind=='O'||kind=='M') ++tail.event_returns;
        else return false;
        return true;
    }
    std::optional<TailWitness> read(const ListenerPin&) noexcept override {
        return TailWitness{pin,tail,0};
    }
};
struct Sink final : TerminalSink {
    OwnedFixtureListener& pipe;
    unsigned calls{};
    explicit Sink(OwnedFixtureListener& p) noexcept : pipe(p) {}
    bool publish(TerminalCandidate candidate) noexcept override {
        ++calls;
        return pipe.closed() && same_listener(candidate.listener,pin)
               && candidate.initial.realtime_lost==2 && candidate.stop.realtime_lost==3
               && !candidate.frame.empty();
    }
};
enum class RawCase { good, argument_form, wrong_name, missing, raw_start, wrong_handle, wrong_ordinal, uncertain };
struct RawReader final : NativeControllerReader {
    NativeObservation observation{};
    RawCase test_case;
    unsigned reads{};
    explicit RawReader(RawCase v) noexcept : test_case(v) {}
    const NativeObservation* read_native(const ListenerPin&) noexcept override {
        ++reads;
        return test_case==RawCase::missing ? nullptr : &observation;
    }
};

void run_raw(RawCase variant) {
    Witness callbacks;
    OwnedFixtureListener pipe(pin,callbacks);
    require(pipe.start(provider) && pipe.resume(pin),31);
    const auto& cb=pipe.binding();
    const RetainedWorkerPin wp{provider,session,pin.generation,1,1,&cb.context()};
    const Route route{pin,7,9,pipe.id()};
    constexpr TRACEHANDLE handle=37;
    constexpr std::wstring_view name=L"DF45-Synthetic";
    const auto start=block(realtime,0,0), query_in=block(0,0,0), stop_in=block(0,0,0);
    auto start_out=start, query_out=block(realtime,2,1), stop_out=block(realtime,3,4);
    name.copy(start_out.logger,name.size());
    name.copy(query_out.logger,name.size());
    name.copy(stop_out.logger,name.size());
    const LoggerPin log{route,name,handle};
    StartQuery local{name,handle,0,start,start_out,{handle,{}},query_in,query_out,0};
    RawReader reader(variant);
    reader.observation={RawWindow{route,name,handle,0,start,start_out,{handle,{}},{handle,{}},
                         query_in,query_out,stop_in,stop_out,0,0,0,10,20,30},1u,0u};
    auto& other=reader.observation.raw;
    if (variant==RawCase::argument_form) other.query_target={0,name};
    if (variant==RawCase::wrong_name) other.query_out.logger[0]=L'Z';
    if (variant==RawCase::raw_start) local.start_out.logger[0]=L'Z';
    if (variant==RawCase::wrong_handle) other.stop_target.trace_handle=handle+1;
    if (variant==RawCase::wrong_ordinal) other.process_return=31;
    if (variant==RawCase::uncertain) reader.observation.max_possible_loss.reset();

    Sink sink(pipe);
    RawBoundBridge bridge(log,local,pipe.worker(),wp,cb,callbacks,reader,pipe,sink);
    require(pipe.put('M') && pipe.put('O') && pipe.put('B') && pipe.progress(),32);
    require(bridge.stop_enter(route,10,{handle,{}},stop_in,pipe.healthy(pin))
            ==TerminalState::awaiting_stop,33);
    require(bridge.stop_return(route,20,0,stop_out)==TerminalState::awaiting_worker,34);
    require(pipe.finish(pin,false),35);
    require(bridge.process_return(route,30,0)==TerminalState::awaiting_worker,36);
    const bool good=variant==RawCase::good;
    require(bridge.poll()==(good?TerminalState::published_candidate:TerminalState::held),37);
    require(bridge.poll()==TerminalState::consumed && reader.reads==1 &&
            pipe.closed()==good && sink.calls==(good?1u:0u),38);
}
}
#endif
int main() {
#ifndef _WIN32
    return 1;
#else
    unsigned count{};
    for (auto variant:{RawCase::good,RawCase::argument_form,RawCase::wrong_name,RawCase::missing,
             RawCase::raw_start,RawCase::wrong_handle,RawCase::wrong_ordinal,RawCase::uncertain}) {
         run_raw(variant); ++count;
    }
    std::cout<<"{\"cases\":"<<count<<",\"etw_started\":false,\"stop_issued\":false,"
              "\"qualification\":false,\"scope\":\"native_abi_synthetic_only\"}\n";
    return 0;
#endif
}

