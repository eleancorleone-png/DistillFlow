#pragma once
// R15, passive controller evidence only. No session creation/control, no trace
// reader, no authorization or retry. The strict profile remains raw 0x100.
// W07-Q03-RT-Joined-Shape-R1, RT-E-ZERO-01 and RT-E-PAIR-04 (Block v1).
#include <cstdint>
#include <optional>
#include <tuple>

namespace df::rt::r15 {
using U = std::uint32_t;
using Seq = std::uint64_t;
constexpr U unknown = 0xffffffffu;
constexpr U realtime = 0x100u;

// Preserve both sides of the in/out ABI. In particular, the input offset
// may survive unchanged (including a nonzero offset into an empty slot).
struct Input {
    U mode{unknown}, offset{unknown};
    bool layout{};
};
struct Reply {
    U status{unknown}, mode{unknown}, offset{unknown};
    U rt{}, file{}, events{};
    bool layout{};
};
struct Window {
    Input start, query_in, stop_in;
    Reply query, stop;
    // Observed serial instrumentation positions, NOT ETW timestamps.
    Seq stop_enter{}, stop_return{}, process_return{};
    U process_status{unknown};
    Seq start_return{}, query_enter{}, query_return{};
};

enum class Check { incomplete, raw_mode, file_offset, order, counters, disagree, matched };
inline Check profile(const Input& start,const Input& in,const Reply& out) noexcept {
    if (!start.layout || !in.layout || !out.layout || out.status) return Check::incomplete;
    if (start.mode!=realtime || in.mode!=0 || out.mode!=start.mode) return Check::raw_mode;
    if (start.offset || in.offset || out.offset) return Check::file_offset;
    return Check::matched;
}
inline bool equal(Input a,Input b) noexcept {
    return std::tie(a.mode,a.offset,a.layout)==std::tie(b.mode,b.offset,b.layout);
}
inline bool equal(Reply a,Reply b) noexcept {
    return std::tie(a.status,a.mode,a.offset,a.rt,a.file,a.events,a.layout)==
           std::tie(b.status,b.mode,b.offset,b.rt,b.file,b.events,b.layout);
}
// Only compare AFTER a separate observer supplied the original window,
// including an upper bound for this interval and pre-close call history.
// Neither a zero status nor a joined thread establishes a natural return.
inline Check compare(const Window& a,const Window& b,
                     std::optional<U> max_possible_loss,U prior_closes) noexcept {
    if (!equal(a.start,b.start) || !equal(a.query_in,b.query_in) ||
        !equal(a.stop_in,b.stop_in) || !equal(a.query,b.query) || !equal(a.stop,b.stop) ||
        a.stop_enter!=b.stop_enter || a.stop_return!=b.stop_return ||
        a.process_return!=b.process_return || a.process_status!=b.process_status ||
        a.start_return!=b.start_return || a.query_enter!=b.query_enter || a.query_return!=b.query_return)
        return Check::disagree;
    const auto q=profile(a.start,a.query_in,a.query);
    if (q!=Check::matched) return q;
    const auto s=profile(a.start,a.stop_in,a.stop);
    if (s!=Check::matched) return s;
    if (a.process_status || prior_closes || !a.start_return ||
        a.start_return>=a.query_enter || a.query_enter>=a.query_return || a.query_return>=a.stop_enter ||
        a.stop_enter>=a.stop_return || a.stop_enter>=a.process_return ||
        a.stop_return==a.process_return) return Check::order;
    if (a.query.file || a.stop.file || a.stop.events<a.query.events ||
        a.stop.rt<=a.query.rt || !max_possible_loss ||
        a.stop.rt-a.query.rt>*max_possible_loss) return Check::counters;
    return Check::matched;
}
}

#ifdef _WIN32
#include "callback-tail-win.h"
#include <cstddef>
namespace df::rt::r15 {
// Narrow adapter for the original hosted x64 probe layout. Other layouts
// must not be reinterpreted. Wnode.Guid is prefilled: agreement is only a
// consistency check. A zero logfile offset does not authenticate the target.
struct Block { EVENT_TRACE_PROPERTIES p; WCHAR logger[1025], file[1025]; };
static_assert(EVENT_TRACE_REAL_TIME_MODE==realtime && sizeof(void*)==8 &&
              offsetof(Block,logger)==120 && offsetof(Block,file)==2170);
inline bool layout(const Block& b,const ListenerPin& pin) noexcept {
    return b.p.Wnode.BufferSize==sizeof(Block) &&
           b.p.LoggerNameOffset==offsetof(Block,logger) &&
           IsEqualGUID(b.p.Wnode.Guid,pin.session);
}
inline Input before(const Block& b,const ListenerPin& pin) noexcept {
    return {b.p.LogFileMode,b.p.LogFileNameOffset,layout(b,pin)};
}
inline Reply after(const Block& b,const ListenerPin& pin,ULONG status) noexcept {
    const auto& p=b.p;
    return {status,p.LogFileMode,p.LogFileNameOffset,p.RealTimeBuffersLost,
            p.LogBuffersLost,p.EventsLost,layout(b,pin)};
}
struct Route {
    ListenerPin listener;
    Seq controller{},reader{}; // pinned correlation IDs, not usable OS handles
    DWORD worker{};
};
inline bool same(const Route& a,const Route& b) noexcept {
    return same_listener(a.listener,b.listener) && a.controller && a.reader && a.controller!=a.reader && a.worker &&
        a.controller==b.controller && a.reader==b.reader && a.worker==b.worker;
}
struct OpeningOrder { Seq start_return{},query_enter{},query_return{}; };
struct Observation {
    Route route;
    Window window;
    std::optional<U> max_possible_loss;
    U prior_closes{unknown};
};
struct IndependentControllerReader {
    virtual ~IndependentControllerReader()=default;
    virtual std::optional<Observation> read_controller(const ListenerPin&) noexcept=0;
};

// One serialized owner. Retain the worker, its context and all endpoint
// objects until terminal completion or out-of-band cleanup on HOLD.
// This route requires BOTH the original JoinedTailGate (including app queue)
// and a separate readback of the raw control window before close/publication.
class ControllerBridge final : private ConsumerTailGate {
    const Route route_;
    Window w_;
    JoinedTailGate tail_;
    IndependentControllerReader& observer_;
    TerminalLifecycle life_;
    bool done_{};

    static RtCounters counters(const Reply& x) noexcept { return {x.rt,x.file,x.events}; }
    TerminalState latch(TerminalState state=TerminalState::held) noexcept {
        if (state==TerminalState::held || state==TerminalState::published_candidate ||
            state==TerminalState::consumed) done_=true;
        return state;
    }
    bool verify(const ListenerPin& pin,HANDLE h,DWORD id,
                const df_q03_rt_passive_context_008& ctx) noexcept override {
        if (!same_listener(route_.listener,pin) || id!=route_.worker ||
            !tail_.verify(pin,h,id,ctx)) return false;
        const auto copy=observer_.read_controller(pin);
        return copy && same(route_,copy->route) &&
            compare(w_,copy->window,copy->max_possible_loss,copy->prior_closes)==Check::matched;
    }
public:
    // start/query_in must be retained pre-call copies, not overwritten outputs.
    ControllerBridge(Route route,const Block& start,const Block& query_in,ULONG query_status,
            const Block& query_out,OpeningOrder opening,HANDLE worker,const RetainedWorkerPin& worker_pin,
            const BoundTailCallbacks& callbacks,IndependentTailReader& tail,
            IndependentControllerReader& observer,ConsumerClose& consumer,TerminalSink& sink) noexcept
        : route_(route),
          w_{before(start,route.listener),before(query_in,route.listener),{},
             after(query_out,route.listener,query_status),{},0,0,0,unknown,
             opening.start_return,opening.query_enter,opening.query_return},
          tail_(callbacks,tail),observer_(observer),
          life_(route.listener,counters(w_.query),worker,route.worker,worker_pin,
                callbacks.context(),consumer,sink,this) {}
    ControllerBridge(Route,const Block&,const Block&,ULONG,const Block&,OpeningOrder,HANDLE,
        const RetainedWorkerPin&,const BoundTailCallbacks&&,IndependentTailReader&,
        IndependentControllerReader&,ConsumerClose&,TerminalSink&)=delete;
    ControllerBridge(const ControllerBridge&)=delete;
    ControllerBridge& operator=(const ControllerBridge&)=delete;
    const Window& raw() const noexcept { return w_; }

    // These are instrumentation reports only; no method issues a STOP.
    TerminalState stop_enter(const Route& observed,Seq ordinal,const Block& input,
                             bool progress) noexcept {
        if (done_) return TerminalState::consumed;
        if (w_.stop_enter || !w_.start_return || w_.start_return>=w_.query_enter ||
            w_.query_enter>=w_.query_return || w_.query_return>=ordinal || !same(route_,observed)) return latch();
        w_.stop_enter=ordinal;
        w_.stop_in=before(input,route_.listener);
        if (profile(w_.start,w_.query_in,w_.query)!=Check::matched ||
            w_.query.file || !w_.stop_in.layout || w_.stop_in.mode || w_.stop_in.offset) return latch();
        return latch(life_.stop_enter(observed.listener,progress));
    }
    TerminalState stop_return(const Route& observed,Seq ordinal,ULONG status,
                              const Block& output) noexcept {
        if (done_) return TerminalState::consumed;
        if (w_.stop_return || !w_.stop_enter || ordinal<=w_.stop_enter ||
            ordinal==w_.process_return || !same(route_,observed)) return latch();
        w_.stop_return=ordinal;
        w_.stop=after(output,route_.listener,status);
        if (profile(w_.start,w_.stop_in,w_.stop)!=Check::matched) return latch();
        return latch(life_.stop_return(observed.listener,status,counters(w_.stop)));
    }
    TerminalState process_return(const Route& observed,Seq ordinal,ULONG status) noexcept {
        if (done_) return TerminalState::consumed;
        if (w_.process_return || !w_.stop_enter || ordinal<=w_.stop_enter ||
            ordinal==w_.stop_return || !same(route_,observed)) return latch();
        w_.process_return=ordinal;
        w_.process_status=status;
        return latch(life_.process_return(observed.listener,status));
    }
    TerminalState poll() noexcept {
        return done_?TerminalState::consumed:latch(life_.poll());
    }
};
}
#endif
