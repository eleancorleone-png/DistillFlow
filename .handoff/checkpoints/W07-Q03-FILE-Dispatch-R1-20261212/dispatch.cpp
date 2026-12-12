// C++17 standalone TU. Offline typed snapshots only. Include E3 once (it includes E2).
#if defined(DF6_FILE_E2_SELFTEST) || defined(DF6_FILE_E3_SELFTEST)
#error Do not combine test entry points
#endif
#include <iterator>
#include "../W07-Q03-FILE-Private-Mode-E3-20261212/private_file.cpp"
namespace df6::q03_file_dispatch {
using namespace df6::q03_file_e3;
enum class Kind : u32 { none=0, sequential=1, private_in_proc=0x20801 };
struct Scope { Hash host{},boot{},attempt{},lease{}; };
struct Copy { Scope scope{}; View view{}; u32 stop_calls{},requested{}; };
struct Plan { Scope scope{}; Kind kind{}; Profile profile{}; };
enum class Outcome { rejected, no_file_loss, e2_consistency_only, e3_consistency_only };
struct Hold {
    Outcome reason;
    static constexpr bool qualified=false, authorize=false, release=false, retry=false;
};
bool same(const Scope& a,const Scope& b) noexcept {
    return a.host==b.host && a.boot==b.boot && a.attempt==b.attempt && a.lease==b.lease;
}
[[nodiscard]] Hold check(const Plan& plan,const Copy& a,const Copy& b) noexcept {
    const auto& s=plan.scope;
    const auto& e=plan.profile;
    const Hash* ids[]={&s.host,&s.boot,&s.attempt,&s.lease,&e.pins.run,&e.pins.generation,
        &e.pins.object,&e.pins.etl,&e.controller,&e.observer,&e.actual_path};
    const Hold reject{Outcome::rejected};
    for(auto i=std::begin(ids);i!=std::end(ids);++i) {
        if(!present(**i)) return reject;
        for(auto j=std::begin(ids);j!=i;++j) if(**i==**j) return reject;
    }
    if(&a==&b || e.requested_mode!=static_cast<u32>(plan.kind))return reject;
    for(const auto* v:{&a,&b})
        if(!same(s,v->scope)||v->stop_calls!=1||v->requested!=e.requested_mode||
           v->view.actual_path!=e.actual_path)return reject;
    if(plan.kind==Kind::sequential) {
        const auto r=reconcile(e.pins,e.controller,e.observer,a.view.record,b.view.record);
        if(r==Result::positive_counter_consistency_only)return {Outcome::e2_consistency_only};
        if(r==Result::zero_file_loss)return {Outcome::no_file_loss};
    } else if(plan.kind==Kind::private_in_proc) {
        const auto r=inspect(e,a.view,b.view);
        if(r.check==Check::counter_consistent_only)return {Outcome::e3_consistency_only};
        if(r.check==Check::no_file_loss)return {Outcome::no_file_loss};
    }
    return reject;
}
}