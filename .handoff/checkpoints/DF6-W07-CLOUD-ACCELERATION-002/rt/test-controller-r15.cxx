#define NOMINMAX
#include "controller-receipts-r15.h"
#ifdef _WIN32
#include "owned-listener-win.h"
#endif
#include <cstdlib>
#include <iostream>
#include <initializer_list>
#include <type_traits>

namespace {
using namespace df::rt::r15;
void require(bool ok,int rc) {
    if (!ok) { std::cerr<<"RT R15 check "<<rc<<" failed\n"; std::exit(rc); }
}
Window fixture(bool overlap=false) {
    return {{realtime,0,true},{0,0,true},{0,0,true},
            {0,realtime,0,2,0,1,true},{0,realtime,0,3,0,4,true},
            10,overlap?30u:20u,overlap?20u:30u,0,1,2,3};
}
unsigned portable() {
    unsigned n{};
    const auto a=fixture();
    auto test=[&](Check expected,auto change) {
        auto b=a;
        change(b);
        const auto copy=b;
        require(compare(b,copy,1,0)==expected,1);
        ++n;
    };
    test(Check::matched,[](auto&){});
    test(Check::matched,[](auto& b){ b=fixture(true); });
    for (const auto mode:{0x400100u,0x800100u,0x1u}) {
        test(Check::raw_mode,[&](auto& b){ b.query.mode=b.stop.mode=mode; });
        test(Check::raw_mode,[&](auto& b){ b.stop.mode=mode; });
        test(Check::raw_mode,[&](auto& b){ b.start.mode=b.query.mode=b.stop.mode=mode; });
    }
    test(Check::file_offset,[](auto& b){ b.query_in.offset=b.query.offset=2170; });
    test(Check::file_offset,[](auto& b){ b.stop.offset=2170; });
    test(Check::file_offset,[](auto& b){ b.stop_in.offset=2170; });
    test(Check::file_offset,[](auto& b){ b.start.offset=2170; });
    test(Check::incomplete,[](auto& b){ b.query.layout=false; });
    for (const auto status:{234u,2402u,5u})
        test(Check::incomplete,[&](auto& b){ b.stop.status=status; });
    test(Check::counters,[](auto& b){ b.stop.rt=2; }); // EventsLost cannot substitute
    test(Check::counters,[](auto& b){ b.stop.file=1; });
    test(Check::counters,[](auto& b){ b.stop.events=0; });
    test(Check::counters,[](auto& b){ b.query.rt=0xffffffffu; });
    test(Check::counters,[](auto& b){ b.stop.rt=4; });
    test(Check::order,[](auto& b){ b.start_return=0; });
    test(Check::order,[](auto& b){ b.query_enter=b.start_return; });
    test(Check::order,[](auto& b){ b.query_return=b.query_enter; });
    test(Check::order,[](auto& b){ b.query_return=b.stop_enter; });
    auto stale_query=a; ++stale_query.query_return;
    require(compare(a,stale_query,1,0)==Check::disagree,5); ++n;
    test(Check::order,[](auto& b){ b.process_return=b.stop_enter; });
    test(Check::order,[](auto& b){ b.process_return=b.stop_return; });
    test(Check::order,[](auto& b){ b.process_status=1223; });
    require(compare(a,a,std::nullopt,0)==Check::counters,2); ++n;
    for (const auto closes:{1u,unknown}) {
        require(compare(a,a,1,closes)==Check::order,3); ++n;
    }
    for (auto b:{fixture(),fixture(true)}) {
        if (b.stop_return==20) ++b.stop.events;
        require(compare(a,b,1,0)==Check::disagree,4); ++n;
    }
    return n;
}

#ifdef _WIN32
using namespace df::rt;
static_assert(!std::is_constructible_v<ControllerBridge,Route,const Block&,const Block&,ULONG,
              const Block&,OpeningOrder,HANDLE,const RetainedWorkerPin&,BoundTailCallbacks&&,IndependentTailReader&,
              IndependentControllerReader&,ConsumerClose&,TerminalSink&>);
constexpr GUID provider{0x12345678,0x1234,0x1234,{0x12,0x34,0x12,0x34,0x56,0x78,0x9a,0xbc}};
constexpr GUID session{0x22345678,0x1234,0x1234,{0x12,0x34,0x12,0x34,0x56,0x78,0x9a,0xbc}};
constexpr ListenerPin pin{session,31,42};
enum class Case { regular, overlap, same_reader, query_mode, stop_mode, offset, input_guid, stop_guid,
                  incomplete_stop, process_cancel, stale_query, missing_process, foreign_reader,
                  queue_drop, missing_copy, other_window, prior_close, repeated_stop };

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

// Test endpoints only. The callback journal comes from ReturnTap, not the
// projection; a separate schedule supplies observations, not the bridge.
struct Witness final : ReturnTap,IndependentTailReader,IndependentControllerReader {
    Case variant;
    Route expected{};
    CallbackTail observed_tail{};
    unsigned tails{},windows{};
    explicit Witness(Case c) noexcept : variant(c) {}
    bool observed(char kind,DWORD id) noexcept override {
        if (observed_tail.callback_thread && observed_tail.callback_thread!=id) return false;
        observed_tail.callback_thread=id;
        if (kind=='B') {
            ++observed_tail.buffer_returns;
            observed_tail.events_at_last_buffer=observed_tail.event_returns;
        } else if (kind=='O' || kind=='M') ++observed_tail.event_returns;
        else return false;
        return true;
    }
    std::optional<TailWitness> read(const ListenerPin&) noexcept override {
        ++tails;
        return TailWitness{pin,observed_tail,variant==Case::queue_drop?1u:0u};
    }
    std::optional<Observation> read_controller(const ListenerPin&) noexcept override {
        ++windows;
        if (variant==Case::missing_copy) return std::nullopt;
        auto w=fixture(variant==Case::overlap);
        if (variant==Case::other_window) ++w.stop.events;
        return Observation{expected,w,1u,variant==Case::prior_close?1u:0u};
    }
};
struct Sink final : TerminalSink {
    OwnedFixtureListener& pipe;
    unsigned calls{};
    explicit Sink(OwnedFixtureListener& p) noexcept : pipe(p) {}
    bool publish(TerminalCandidate t) noexcept override {
        ++calls;
        return pipe.closed() && same_listener(t.listener,pin) && !t.frame.empty() &&
            t.initial.realtime_lost==2 && t.stop.realtime_lost==3 &&
            t.stop.file_lost==0 && t.stop.events_lost==4;
    }
};

void run(Case c) {
    Witness witness(c);
    OwnedFixtureListener pipe(pin,witness);
    require(pipe.start(provider) && pipe.resume(pin),10);
    const auto& cb=pipe.binding();
    const RetainedWorkerPin wp{provider,session,pin.generation,1,1,&cb.context()};
    const Route route{pin,7,c==Case::same_reader?7u:9u,pipe.id()};
    witness.expected=route;
    auto start=block(realtime,0,0),query_in=block(0,0,0),query=block(realtime,2,1);
    auto stop=block(0,0,0);
    if (c==Case::query_mode) query.p.LogFileMode=0x400100;
    if (c==Case::offset) query.p.LogFileNameOffset=2170;
    if (c==Case::input_guid) query_in.p.Wnode.Guid=provider;
    Sink sink(pipe);
    ControllerBridge bridge(route,start,query_in,0,query,OpeningOrder{1,2,c==Case::stale_query?10u:3u},pipe.worker(),wp,
                            cb,witness,witness,pipe,sink);
    require(pipe.put('M') && pipe.put('O') && pipe.put('B') && pipe.progress(),11);
    const bool early=c==Case::query_mode || c==Case::offset || c==Case::input_guid ||
                     c==Case::same_reader || c==Case::stale_query;
    require(bridge.stop_enter(route,10,stop,pipe.healthy(pin))==
            (early?TerminalState::held:TerminalState::awaiting_stop),12);
    if (c==Case::query_mode) require(bridge.raw().query.mode==0x400100,13);
    stop=block(realtime,3,4);
    if (c==Case::stop_mode) stop.p.LogFileMode=0x400100;
    if (c==Case::stop_guid) stop.p.Wnode.Guid=provider;
    const bool overlap=c==Case::overlap;
    const bool reject=c==Case::stop_mode || c==Case::stop_guid || c==Case::incomplete_stop;
    auto report_stop=[&] {
        return bridge.stop_return(route,overlap?30u:20u,c==Case::incomplete_stop?234u:0u,stop);
    };
    if (!overlap) require(report_stop()==(early?TerminalState::consumed:
                        reject?TerminalState::held:TerminalState::awaiting_worker),14);
    if (c==Case::stop_mode) require(bridge.raw().stop.mode==0x400100,15);
    if (c==Case::repeated_stop) require(report_stop()==TerminalState::held,16);
    require(pipe.finish(pin,early||reject),17);
    if (c==Case::missing_process) {
        // Even a clean worker exit with an intact tail cannot publish.
        require(bridge.poll()==TerminalState::awaiting_worker && !witness.tails &&
                !pipe.closed() && !sink.calls,18);
        return;
    }
    auto seen=route;
    if (c==Case::foreign_reader) ++seen.reader;
    const bool invalid_return=c==Case::foreign_reader || c==Case::process_cancel;
    const bool consumed=early || reject || c==Case::repeated_stop;
    require(bridge.process_return(seen,overlap?20u:30u,c==Case::process_cancel?1223u:0u)==
            (consumed?TerminalState::consumed:invalid_return?TerminalState::held:
            overlap?TerminalState::awaiting_stop:TerminalState::awaiting_worker),19);
    if (overlap) require(bridge.poll()==TerminalState::awaiting_stop &&
                         report_stop()==TerminalState::awaiting_worker,20);
    const bool good=c==Case::regular || overlap;
    require(bridge.poll()==(consumed||invalid_return?TerminalState::consumed:
            good?TerminalState::published_candidate:TerminalState::held),21);
    require(bridge.poll()==TerminalState::consumed && pipe.closed()==good &&
            sink.calls==(good?1u:0u),22);
    require(witness.tails==(consumed||invalid_return?0u:1u) &&
            witness.windows==(consumed||invalid_return||c==Case::queue_drop?0u:1u),23);
}
#endif
}

int main() {
    const auto checks=portable();
    unsigned cases{};
#ifdef _WIN32
    for (auto c:{Case::regular,Case::overlap,Case::same_reader,Case::query_mode,Case::stop_mode,Case::offset,
                Case::input_guid,Case::stop_guid,Case::incomplete_stop,Case::process_cancel,
                Case::missing_process,Case::foreign_reader,Case::queue_drop,Case::missing_copy,
                Case::other_window,Case::prior_close,Case::repeated_stop}) {
        run(c); ++cases;
    }
#endif
    std::cout<<"{\"status\":\"passed_synthetic_only\",\"decision\":\"HOLD\","
             <<"\"qualified\":false,\"etw_started\":false,\"natural_drain_proven\":false,"
             <<"\"portable_checks\":"<<checks<<",\"native_bridge_cases\":"<<cases
             <<",\"native_bridge\":"<<(cases?"true":"false")<<"}\n";
}
