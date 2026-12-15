#pragma once
#include "native-reader-identity.h"
#include "../../.handoff/checkpoints/DF6-W07-Q03-FILE-SPRINT-R1/q03_file_composition.h"

namespace df::file_r1 {
// Construct inside the real observer from independently resolved pins. The
// wrapped endpoints must still independently authenticate STOP, lease and phase.
class IdentityBoundFilePorts {
    using Ports=df_q03_file::completion_ports_r1;
    using Req=df_q03_file::request;
    using Lease=df_q03_file::read_lease;
    using Phase=df_q03_file::authority_phase_r1;
    using Verdict=df_q03_file::authority_verdict_r1;
    Ports upstream_;
    CheckedSid observer_{}, controller_{};
    std::size_t observer_size_{}, controller_size_{};
    bool pins_ok_{};

    SidBytes observer() const noexcept {return {observer_.bytes.data(),observer_size_};}
    SidBytes controller() const noexcept {return {controller_.bytes.data(),controller_size_};}
    bool local() const noexcept {
        return pins_ok_ && verify_local_reader(observer(),controller())==LocalReaderIdentity::match;
    }
    bool on_lease(const Lease& l) const noexcept {
        return pins_ok_ && l.observer_sid_bytes<=sizeof(l.observer_sid) &&
            verify_local_reader_lease(observer(),controller(),{l.observer_sid,l.observer_sid_bytes});
    }
    static bool stop(void* ctx,const df_q03_file::ctrl::scope& scope,
                     const df_q03_file::ctrl::notes& n,const Req& r) noexcept {
        auto& s=*static_cast<IdentityBoundFilePorts*>(ctx);
        return s.local() && s.upstream_.verify_stop(s.upstream_.context,scope,n,r) && s.local();
    }
    static bool bind(void* ctx,HANDLE h,const Req& r,Lease& l) noexcept {
        auto& s=*static_cast<IdentityBoundFilePorts*>(ctx);
        Lease proposed{};
        if(!h || h==INVALID_HANDLE_VALUE || !s.local() ||
           !s.upstream_.bind_fresh_reader_lease(s.upstream_.context,h,r,proposed) ||
           proposed.original!=h || !s.on_lease(proposed)) return false;
        l=proposed;
        return true;
    }
    static Verdict current(void* ctx,Phase phase,const Req& r,const Lease& l) noexcept {
        auto& s=*static_cast<IdentityBoundFilePorts*>(ctx);
        if(!s.on_lease(l)) return Verdict::denied;
        const auto v=s.upstream_.current(s.upstream_.context,phase,r,l);
        return s.on_lease(l) ? v : Verdict::denied;
    }
public:
    IdentityBoundFilePorts(const Ports& upstream,SidBytes observer,SidBytes controller) noexcept
      : upstream_(upstream),observer_size_(observer.size),controller_size_(controller.size) {
        pins_ok_=observer_.load(observer) && controller_.load(controller) &&
            !EqualSid(observer_.bytes.data(),controller_.bytes.data());
    }
    IdentityBoundFilePorts(const IdentityBoundFilePorts&)=delete;
    IdentityBoundFilePorts& operator=(const IdentityBoundFilePorts&)=delete;
    // Keep this adapter alive for the synchronous call to finish_after_stop.
    [[nodiscard]] Ports callbacks() & noexcept {
        if(!pins_ok_ || !upstream_.verify_stop || !upstream_.bind_fresh_reader_lease || !upstream_.current)
            return {};
        return {stop,bind,current,this};
    }
};

[[nodiscard]] inline df_q03_file::observed_only_r1 finish_after_stop_with_reader_identity(
    df_q03_file::file_composition_r1& composition,const df_q03_file::request& req,
    const df_q03_file::returned_stop_r1& stop,const df_q03_file::completion_ports_r1& approved,
    SidBytes observer,SidBytes controller,BYTE* scratch,DWORD capacity) noexcept {
    IdentityBoundFilePorts pins(approved,observer,controller);
    return composition.finish_after_stop(req,stop,pins.callbacks(),scratch,capacity);
}
}
