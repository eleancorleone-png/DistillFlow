#ifndef DF_Q03_E2_SEQUENTIAL_CONTROLLER_R1_H
#define DF_Q03_E2_SEQUENTIAL_CONTROLLER_R1_H
#include "../DF6-W07-Q03-FILE-CAPTURE-BIND-R1/e2_stop_export_r1.h"

namespace df6::q03_file_e2_controller {
using namespace df6::q03_file_e2_export;
using digest = std::array<byte,32>;
using session_id = std::array<byte,16>;
using tick = std::uint64_t;
struct scope {
    digest attempt{}, generation{};
    session_id session{};
    tick begin{}, end{};
};
struct notes {
    pair snapshots{};
    tick begin{}, query_before{}, query_after{}, stop_before{}, stop_after{}, end{};
    std::uint32_t initial_file_lost{}, final_file_lost{}, file_loss_delta{};
};
enum class outcome { refused, observed_only_not_sealed };

// This bridge consumes actual values returned to an ALREADY admitted owner.
// It has no capture API calls, clock calls, authority, file IO, or signing.
// Echoed GUID and pinned scope are not provenance. Caller must supply same
// exclusively owned StartTrace control lineage, single QPC domain, and its
// actual per-call statuses; do not synthesize success or call STOP twice.
class sequential_join_once {
    scope pinned_;
    std::array<byte,120> baseline_{};
    tick query_before_{}, query_after_{};
    bool accepted_query_=false, queried_=false, settled_=false;
    template<class V> static bool nonzero(const V& x) noexcept { return x != V{}; }
    bool scope_valid() const noexcept {
        return nonzero(pinned_.attempt) && nonzero(pinned_.generation) &&
            nonzero(pinned_.session) && pinned_.begin>0 && pinned_.end>pinned_.begin &&
            pinned_.end<=INT64_MAX;
    }
    bool same_scope(const scope& v) const noexcept {
        return v.attempt==pinned_.attempt && v.generation==pinned_.generation &&
            v.session==pinned_.session && v.begin==pinned_.begin && v.end==pinned_.end;
    }
    bool properties_ok(const std::array<byte,120>& p) const noexcept {
        return u32(p,0)>=p.size() && u32(p,64)==1 && u32(p,100)==0 &&
            std::equal(pinned_.session.begin(),pinned_.session.end(),p.begin()+24);
    }
public:
    explicit sequential_join_once(const scope& p) noexcept : pinned_(p) {}
    sequential_join_once(const sequential_join_once&)=delete;
    sequential_join_once& operator=(const sequential_join_once&)=delete;

    [[nodiscard]] bool take_query_result(const scope& sc, std::uint32_t operation,
            std::uint32_t status, tick before, tick after,
            const std::array<byte,120>& properties) noexcept {
        if(queried_ || settled_) return false;
        queried_=true;
        if(!scope_valid() || !same_scope(sc) || operation!=0 || status!=0 ||
            before<pinned_.begin || before>=after || after>=pinned_.end ||
            !properties_ok(properties)) return false;
        baseline_=properties;query_before_=before;query_after_=after;
        return accepted_query_=true;
    }
    [[nodiscard]] outcome take_stop_result(const scope& sc, std::uint32_t operation,
            std::uint32_t status, tick before, tick after,
            const std::array<byte,120>& properties,
            const std::array<byte,280>& observed_header, notes& out) noexcept {
        out={};
        if(settled_) return outcome::refused;
        settled_=true;
        if(!accepted_query_ || !same_scope(sc) || before<query_after_ || before>=after ||
            after>pinned_.end || !properties_ok(properties)) return outcome::refused;
        pair exported{};
        if(prepare(operation,status,properties.data(),properties.size(),
                   observed_header.data(),observed_header.size(),exported)
                != df6::q03_file_e2_export::status::prepared_not_sealed)
            return outcome::refused;
        const auto first=u32(baseline_,96), last=u32(exported.stop,96);
        if(last<first || u32(exported.stop,88)<u32(baseline_,88) ||
           u32(exported.stop,92)<u32(baseline_,92) || !u32(exported.stop,92) ||
           u32(exported.stop,92)!=u32(exported.header,36) ||
           u32(exported.stop,88)!=u32(exported.header,48) ||
           last!=u32(exported.header,276)) return outcome::refused;
        out={exported,pinned_.begin,query_before_,query_after_,before,after,pinned_.end,
             first,last,last-first};
        return outcome::observed_only_not_sealed;
    }
};
#ifdef _WIN32
static_assert(EVENT_TRACE_CONTROL_QUERY==0);
#endif
} // namespace df6::q03_file_e2_controller
#endif
