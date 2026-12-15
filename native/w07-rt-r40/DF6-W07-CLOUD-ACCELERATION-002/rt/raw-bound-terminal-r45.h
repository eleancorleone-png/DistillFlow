#pragma once
// Mandatory native logger readback for the candidate terminal path. No ETW APIs.
#include "controller-logger-binding-r40.h"

#ifdef _WIN32
namespace df::rt::r45 {
using namespace df::rt::r40;
struct NativeObservation {
    RawWindow raw;
    std::optional<U> max_possible_loss;
    U prior_closes{unknown};
};
struct NativeControllerReader {
    virtual ~NativeControllerReader() = default;
    // Caller independently retains the original through this synchronous read;
    // fields and view targets may not change during the read/comparison.
    virtual const NativeObservation* read_native(const ListenerPin&) noexcept = 0;
};
struct StartQuery {
    std::wstring_view start_name_arg;
    TRACEHANDLE start_handle{};
    ULONG start_status{unknown};
    Block start_in{}, start_out{};
    Target query_target;
    Block query_in{}, query_out{};
    ULONG query_status{unknown};
};

class RawBoundBridge final {
    class Gate final : public IndependentControllerReader {
        const std::wstring name_;
        const LoggerPin pin_;
        // Bind name views only after exact equality to the owned canonical name.
        RawWindow local_{};
        NativeControllerReader& source_;
        bool healthy_{true};
        bool used_{};

        std::wstring_view bind(std::wstring_view v) noexcept {
            if (v!=name_) { healthy_=false; return {}; }
            return name_;
        }
        Target bind(Target t) noexcept {
            if (!target_matches(pin_, t)) { healthy_=false; return {}; }
            return {t.trace_handle,t.trace_handle?std::wstring_view{}:std::wstring_view{name_}};
        }
    public:
        Gate(const LoggerPin& p,const StartQuery& q,NativeControllerReader& s)
          : name_(valid_name(p.session_name)?std::wstring(p.session_name):std::wstring{}),
            pin_{p.route,name_,p.trace_handle},source_(s) {
            local_.route=p.route;
            local_.start_name_arg=bind(q.start_name_arg);
            local_.start_handle=q.start_handle;
            local_.start_status=q.start_status;
            local_.start_in=q.start_in; local_.start_out=q.start_out;
            local_.query_target=bind(q.query_target);
            local_.query_in=q.query_in; local_.query_out=q.query_out;
            local_.query_status=q.query_status;
        }

        bool entered(Seq at,Target target,const Block& b) noexcept {
            if (!healthy_) return false;
            local_.stop_enter=at; local_.stop_target=bind(target); local_.stop_in=b;
            return healthy_;
        }
        void stopped(Seq at,ULONG rc,const Block& out) noexcept {
            local_.stop_return=at; local_.stop_status=rc; local_.stop_out=out;
        }
        void returned(Seq at,ULONG rc) noexcept {
            local_.process_return=at; local_.process_status=rc;
        }

        std::optional<Observation> read_controller(const ListenerPin& expected) noexcept override {
            if (used_ || !healthy_ || !same_listener(expected,pin_.route.listener)) return std::nullopt;
            used_=true;
            const auto* witness=source_.read_native(expected);
            if (!witness) return std::nullopt;
            const auto observed=*witness; // copy raw blocks, numerics and borrowed names once
            if (check_readback(pin_,local_,observed.raw,observed.max_possible_loss,
                    observed.prior_closes)!=Check::matched) return std::nullopt;
            // Use the already-validated local projection, never fetch data from
            // another observer read. The R15 bridge independently compares it.
            auto projected=project(pin_,local_);
            if (!projected) return std::nullopt;
            return Observation{pin_.route,*projected,observed.max_possible_loss,observed.prior_closes};
        }
    };
    Gate gate_;
    ControllerBridge baseline_;
    bool held_{};
public:
    RawBoundBridge(const LoggerPin& p,const StartQuery& q,HANDLE worker,
       const RetainedWorkerPin& wp,const BoundTailCallbacks& callbacks,
       IndependentTailReader& tail,NativeControllerReader& native,
       ConsumerClose& consumer,TerminalSink& sink)
       : gate_(p,q,native),
         baseline_(p.route,q.start_in,q.query_in,q.query_status,q.query_out,
                   worker,wp,callbacks,tail,gate_,consumer,sink) {}
    RawBoundBridge(const LoggerPin&,const StartQuery&,HANDLE,const RetainedWorkerPin&,
                   const BoundTailCallbacks&&,IndependentTailReader&,NativeControllerReader&,
                   ConsumerClose&,TerminalSink&)=delete;
    RawBoundBridge(const RawBoundBridge&)=delete;
    RawBoundBridge& operator=(const RawBoundBridge&)=delete;

    TerminalState stop_enter(const Route& route,Seq at,Target target,const Block& in,
                             bool observed_progress) noexcept {
        if (held_) return TerminalState::consumed;
        if (!gate_.entered(at,target,in)) { held_=true; return TerminalState::held; }
        return baseline_.stop_enter(route,at,in,observed_progress);
    }
    TerminalState stop_return(const Route& route,Seq at,ULONG status,const Block& out) noexcept {
        if (held_) return TerminalState::consumed;
        gate_.stopped(at,status,out);
        return baseline_.stop_return(route,at,status,out);
    }
    TerminalState process_return(const Route& route,Seq at,ULONG status) noexcept {
        if (held_) return TerminalState::consumed;
        gate_.returned(at,status);
        return baseline_.process_return(route,at,status);
    }
    TerminalState poll() noexcept {
        return held_?TerminalState::consumed:baseline_.poll();
    }
};
} // namespace df::rt::r45
#endif

