#pragma once
#include "joined-passive-export.h"

#ifdef _WIN32
namespace df::rt {
enum class TerminalState { awaiting_stop, awaiting_worker, published_candidate, held, consumed };
struct RtCounters { DWORD realtime_lost{}, file_lost{}, events_lost{}; };
struct ListenerPin {
    GUID session{};
    std::uint64_t generation{};
    std::uint64_t attempt{};
};
inline bool same_listener(const ListenerPin& a, const ListenerPin& b) noexcept {
    return a.generation && a.attempt && a.generation==b.generation &&
           a.attempt==b.attempt && IsEqualGUID(a.session,b.session);
}

struct TerminalCandidate {
    ListenerPin listener;
    RtCounters initial, stop;
    std::string frame;
};
// Providers are borrowed and independently supplied; results are local candidate
// results, not identities or signed evidence. The lifecycle never calls ETW.
struct ConsumerClose {
    virtual ~ConsumerClose() = default;
    virtual DWORD close(const ListenerPin&) noexcept = 0;
};
struct TerminalSink {
    virtual ~TerminalSink() = default;
    virtual bool publish(TerminalCandidate) noexcept = 0;
};

// Optional terminal port for stronger evidence on top of the R7 diagnostic.
struct ConsumerTailGate {
    virtual ~ConsumerTailGate() = default;
    virtual bool verify(const ListenerPin&, HANDLE, DWORD,
                        const df_q03_rt_passive_context_008&) noexcept = 0;
};

// Serialized controller event loop only (no calls from callback threads).
// Borrow the original worker/context until its owner observes close or handles
// a HOLD out of band. The adapter never replays an uncertain STOP/close/publish.
class TerminalLifecycle {
    const ListenerPin listener_;
    const RtCounters initial_;
    const HANDLE worker_;
    const DWORD worker_id_;
    const df_q03_rt_passive_context_008& context_;
    RetainedWorkerProjection projection_;
    ConsumerClose& consumer_;
    TerminalSink& sink_;
    ConsumerTailGate* const tail_gate_;
    std::optional<RtCounters> stop_;
    bool stop_entered_{}, process_returned_{}, closed_path_{};
    bool configuration_ok_;

    TerminalState hold() noexcept { closed_path_=true; return TerminalState::held; }

public:
    TerminalLifecycle(const ListenerPin& listener, RtCounters initial, HANDLE worker,
            DWORD worker_id, const RetainedWorkerPin& worker_pin,
            const df_q03_rt_passive_context_008& context, ConsumerClose& consumer,
            TerminalSink& sink, ConsumerTailGate* tail_gate=nullptr) noexcept
        : listener_(listener), initial_(initial), worker_(worker), worker_id_(worker_id),
          context_(context),
          projection_(worker,worker_id,worker_pin,context), consumer_(consumer), sink_(sink),
          tail_gate_(tail_gate),
          configuration_ok_(listener.generation && listener.attempt && !initial.file_lost &&
             nonzero(copy_guid(listener.session)) &&
             IsEqualGUID(listener.session,worker_pin.session) &&
             listener.generation==worker_pin.generation &&
             worker_pin.configured_context== &context) {}
    TerminalLifecycle(const ListenerPin&,RtCounters,HANDLE,DWORD,const RetainedWorkerPin&,
                      const df_q03_rt_passive_context_008&&,ConsumerClose&,TerminalSink&,
                      ConsumerTailGate* = nullptr) = delete;
    TerminalLifecycle(const TerminalLifecycle&) = delete;
    TerminalLifecycle& operator=(const TerminalLifecycle&) = delete;

    // Caller reports owned STOP_ENTER in its serialized instrumentation before
    // invoking the actual control API. This method does not initiate a STOP.
    TerminalState stop_enter(const ListenerPin& observed, bool saw_pre_stop_progress) noexcept {
        if (closed_path_) return TerminalState::consumed;
        if (!configuration_ok_ || !same_listener(listener_,observed) ||
            stop_entered_ || !saw_pre_stop_progress ||
            worker_completion(worker_,worker_id_)!=WorkerSnapshot::worker_pending) return hold();
        // No projection is taken here; the later poll owns the one-shot read.
        stop_entered_=true;
        return TerminalState::awaiting_stop;
    }

    TerminalState stop_return(const ListenerPin& observed, DWORD status,
                              RtCounters final) noexcept {
        if (closed_path_) return TerminalState::consumed;
        if (!stop_entered_ || stop_ || !same_listener(listener_,observed) || status!=ERROR_SUCCESS ||
            final.realtime_lost<=initial_.realtime_lost || final.file_lost ||
            final.events_lost<initial_.events_lost) return hold();
        stop_=final;
        return TerminalState::awaiting_worker;
    }

    // A ProcessTrace return is an independent ordered event, not guessed from
    // the thread exit code. It may be observed before or after STOP_RETURN.
    TerminalState process_return(const ListenerPin& observed, DWORD status) noexcept {
        if (closed_path_) return TerminalState::consumed;
        if (!stop_entered_ || process_returned_ || !same_listener(listener_,observed) ||
            status!=ERROR_SUCCESS) return hold();
        process_returned_=true;
        return stop_ ? TerminalState::awaiting_worker : TerminalState::awaiting_stop;
    }

    TerminalState poll() noexcept {
        if (closed_path_) return TerminalState::consumed;
        if (!configuration_ok_) return hold();
        if (!stop_) return TerminalState::awaiting_stop;
        if (!process_returned_) return TerminalState::awaiting_worker;
        try {
            auto joined=projection_.take();
            if (joined.outcome==WorkerSnapshot::worker_pending)
                return TerminalState::awaiting_worker;
            if (joined.outcome!=WorkerSnapshot::ready || !joined.frame || context_.overflow ||
                !context_.matched_events || !context_.buffer_callbacks)
                return hold();
            // Latch before calling either external port, including uncertain
            // acknowledgement. No publication if closing the consumer failed.
            closed_path_=true;
            if (tail_gate_ && !tail_gate_->verify(listener_,worker_,worker_id_,context_))
                return TerminalState::held;
            if (consumer_.close(listener_)!=ERROR_SUCCESS) return TerminalState::held;
            if (!sink_.publish({listener_,initial_,*stop_,std::move(*joined.frame)})) return TerminalState::held;
            return TerminalState::published_candidate;
        } catch (...) { return hold(); }
    }
};
}
#endif
