#pragma once
#include "terminal-lifecycle-win.h"
#include <limits>
#include <type_traits>

#ifdef _WIN32
namespace df::rt {
struct CallbackTail {
    std::uint64_t event_returns{}, buffer_returns{};
    std::uint64_t events_at_last_buffer{};
    DWORD callback_thread{};
    bool invalid{};
};

inline bool same_tail(const CallbackTail& a,const CallbackTail& b) noexcept {
    return a.event_returns==b.event_returns && a.buffer_returns==b.buffer_returns &&
        a.events_at_last_buffer==b.events_at_last_buffer &&
        a.callback_thread==b.callback_thread && !a.invalid && !b.invalid;
}

// Stable for one consumer lifetime. ETW calls both callbacks serially on
// the ProcessTrace worker. No pointer to any event or buffer escapes a call.
class BoundTailCallbacks final {
    df_q03_rt_passive_context_008 passive_{};
    CallbackTail observed_{};
    ListenerPin listener_{};

    static BoundTailCallbacks* from_context(void* p) noexcept {
        // log.Context points to the first member of a standard-layout object.
        return reinterpret_cast<BoundTailCallbacks*>(p);
    }

    void mark(std::uint64_t& n) noexcept {
        const auto current=GetCurrentThreadId();
        if (!observed_.callback_thread) observed_.callback_thread=current;
        if (observed_.callback_thread!=current || n==(std::numeric_limits<std::uint64_t>::max)()) {
            observed_.invalid=true;
            return;
        }
        ++n;
    }
    static void WINAPI event(PEVENT_RECORD record) noexcept {
        if (!record || !record->UserContext) return;
        auto& self=*from_context(record->UserContext);
        df_q03_rt_on_record_008(record);
        self.mark(self.observed_.event_returns);
    }
    static ULONG WINAPI buffer(PEVENT_TRACE_LOGFILEW log) noexcept {
        if (!log || !log->Context) return TRUE;
        auto& self=*from_context(log->Context);
        const auto answer=df_q03_rt_on_buffer_008(log);
        self.mark(self.observed_.buffer_returns);
        if (!answer) self.observed_.invalid=true;
        self.observed_.events_at_last_buffer=self.observed_.event_returns;
        return answer;
    }

public:
    BoundTailCallbacks()=default;
    BoundTailCallbacks(const BoundTailCallbacks&)=delete;
    BoundTailCallbacks& operator=(const BoundTailCallbacks&)=delete;

    bool configure(EVENT_TRACE_LOGFILEW& log,wchar_t* name,const GUID& provider,
                   const ListenerPin& pin,USHORT id,UCHAR version) noexcept {
        if (!pin.attempt || !df_q03_rt_configure_callbacks_008(
                &passive_,&log,name,&provider,&pin.session,pin.generation,id,version)) return false;
        listener_=pin;
        log.EventRecordCallback=event;
        log.BufferCallback=buffer;
        return true;
    }
    const df_q03_rt_passive_context_008& context() const noexcept { return passive_; }

    // Read only after actual worker synchronization; never close or cancel.
    std::optional<CallbackTail> read_joined(const ListenerPin& attempt,HANDLE worker,DWORD id,
            const df_q03_rt_passive_context_008& pinned) const noexcept {
        if (!same_listener(listener_,attempt) || &pinned!=&passive_ || worker_completion(worker,id)!=WorkerSnapshot::ready ||
            !passive_.bound || passive_.overflow || observed_.invalid ||
            observed_.callback_thread!=id || !observed_.event_returns ||
            !observed_.buffer_returns || observed_.buffer_returns!=passive_.buffer_callbacks ||
            observed_.events_at_last_buffer!=observed_.event_returns) return std::nullopt;
        return observed_;
    }
};
static_assert(std::is_standard_layout_v<BoundTailCallbacks>);

struct TailWitness {
    ListenerPin listener{};
    CallbackTail tail{};
    std::uint64_t application_queue_drops{};
};
struct IndependentTailReader {
    virtual ~IndependentTailReader() = default;
    // Updated by independently held observations, not given local counters.
    virtual std::optional<TailWitness> read(const ListenerPin&) noexcept=0;
};
class JoinedTailGate final : public ConsumerTailGate {
    const BoundTailCallbacks& binding_;
    IndependentTailReader& reader_;
    bool used_{false};
public:
    JoinedTailGate(const BoundTailCallbacks& binding,IndependentTailReader& reader) noexcept
        : binding_(binding),reader_(reader) {}
    JoinedTailGate(const BoundTailCallbacks&&,IndependentTailReader&) = delete;
    JoinedTailGate(const JoinedTailGate&)=delete;
    JoinedTailGate& operator=(const JoinedTailGate&)=delete;

    bool verify(const ListenerPin& pin,HANDLE thread,DWORD id,
                const df_q03_rt_passive_context_008& context) noexcept override {
        if (used_) return false;
        used_=true;
        const auto local=binding_.read_joined(pin,thread,id,context);
        if (!local) return false;
        const auto witness=reader_.read(pin);
        return witness && same_listener(pin,witness->listener) &&
            !witness->application_queue_drops && same_tail(*local,witness->tail);
    }
};
}
#endif
