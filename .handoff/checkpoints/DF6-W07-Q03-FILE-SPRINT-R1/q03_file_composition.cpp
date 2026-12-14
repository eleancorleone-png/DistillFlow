#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define _WIN32_WINNT 0x0A00
#include "q03_file_composition.h"

namespace df_q03_file {
bool file_composition_r1::retain_before_stop(HANDLE anchor,
                 const request& r,const returned_query_r1& q) noexcept {
    if(started_ || finished_) return false;
    started_=true;
    if(r.attempt!=scope_.attempt || r.session_generation!=scope_.generation ||
       !joined_.take_query_result(scope_,q.operation,q.status,q.before,q.after,q.properties))
        return false;
    return armed_=retained_->arm(anchor,r);
}
observed_only_r1 file_composition_r1::finish_after_stop(const request& r,
                 const returned_stop_r1& s,const completion_ports_r1& p,
                 BYTE* scratch,DWORD capacity) noexcept {
    observed_only_r1 out{};
    if(finished_) return out;
    finished_=true;
    if(!armed_ || r.attempt!=scope_.attempt || r.session_generation!=scope_.generation ||
       !p.verify_stop || !p.bind_fresh_reader_lease || !p.current || !scratch ||
       r.expected_original.bytes<=0 || r.expected_original.bytes>static_cast<LONGLONG>(capacity))
        return out;
    ctrl::notes observed{};
    if(joined_.take_stop_result(scope_,s.operation,s.status,s.before,s.after,
                               s.properties,s.header,observed)!=ctrl::outcome::observed_only_not_sealed)
        return out;
    struct stop_context {const completion_ports_r1& ports;const ctrl::scope& scope;
                         const ctrl::notes& observed;} ctx{p,scope_,observed};
    auto verified=+[](void* c,const request& req) noexcept {
        auto& sc=*static_cast<stop_context*>(c);
        return sc.ports.verify_stop(sc.ports.context,sc.scope,sc.observed,req);
    };
    const HANDLE reader=retained_->open_once_after_stop(r,verified,&ctx);
    if(!reader || reader==INVALID_HANDLE_VALUE) return out;
    read_lease lease{};
    if(!p.bind_fresh_reader_lease(p.context,reader,r,lease) || lease.original!=reader) {
        retained_.reset(); // R3 closes only its owned reader, never the borrowed anchor.
        return out;
    }
    out.held=observe_r3_with_phases(*retained_,r,lease,p.current,p.context,scratch,capacity);
    retained_.reset();
    if(out.held.local_same_object) {
        out.unsealed=observed;
        out.complete_local_observation=true;
    }
    return out;
}
}
