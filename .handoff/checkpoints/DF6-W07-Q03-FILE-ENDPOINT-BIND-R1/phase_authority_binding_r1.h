#ifndef DF_Q03_PHASE_AUTHORITY_BINDING_R1_H
#define DF_Q03_PHASE_AUTHORITY_BINDING_R1_H
#include "q03_file_keeper_once_r1.h"
#include <cstddef>
#include <cstdint>
#include <cstring>
namespace df_q03_file {
enum class authority_phase_r1 : std::uint8_t { borrow=1, before_read=2, after_read=3 };
enum class authority_verdict_r1 : std::uint8_t {
    unavailable, denied, observation_only, admitted_with_effect_order
};
using qualified_authority_port_r1 = authority_verdict_r1(*)(
    void*,authority_phase_r1,const request&,const read_lease&) noexcept;

// One serialized R3 keeper only. This does not provision or authenticate a
// provider. The commissioned port must verify independently current grant,
// scope, enrollment, revocation and actual effect ordering per R3. A BR003
// OBSERVED_ALLOWED_NOT_A_GRANT cannot be mapped to admitted_with_effect_order.
class phase_authority_binding_r1 {
    request admitted_{};
    read_lease enrolled_{};
    qualified_authority_port_r1 port_=nullptr;
    void* ctx_=nullptr;
    unsigned next_=1;
    bool invoking_=false, refused_=false;
    static bool pin_same(const q03file::pin& a,const q03file::pin& b) noexcept {
        return a.id.VolumeSerialNumber==b.id.VolumeSerialNumber &&
            std::memcmp(&a.id.FileId,&b.id.FileId,sizeof(a.id.FileId))==0 &&
            a.bytes==b.bytes && a.digest==b.digest;
    }
    bool exact(const request& r,const read_lease& l) const noexcept {
        return r.attempt==admitted_.attempt && r.session_generation==admitted_.session_generation &&
            pin_same(r.expected_original,admitted_.expected_original) &&
            l.attempt==enrolled_.attempt && l.session_generation==enrolled_.session_generation &&
            l.lease_id==enrolled_.lease_id && l.original==enrolled_.original &&
            pin_same(l.original_pin,enrolled_.original_pin) &&
            l.observer_sid_bytes==enrolled_.observer_sid_bytes &&
            std::memcmp(l.observer_sid,enrolled_.observer_sid,enrolled_.observer_sid_bytes)==0;
    }
public:
    phase_authority_binding_r1(const request& r,const read_lease& l,
            qualified_authority_port_r1 port,void* ctx) noexcept
        : admitted_(r),enrolled_(l),port_(port),ctx_(ctx) {
        const FILE_ID_128 missing{};
        refused_=!port || r.attempt==identity{} || r.session_generation==identity{} ||
            l.lease_id==identity{} || l.attempt!=r.attempt ||
            l.session_generation!=r.session_generation || !l.original ||
            l.original==INVALID_HANDLE_VALUE || l.observer_sid_bytes==0 ||
            l.observer_sid_bytes>sizeof(l.observer_sid) ||
            r.expected_original.bytes<=0 || r.expected_original.digest==identity{} ||
            r.expected_original.id.VolumeSerialNumber==0 ||
            std::memcmp(&r.expected_original.id.FileId,&missing,sizeof(missing))==0 ||
            !pin_same(r.expected_original,l.original_pin);
    }
    phase_authority_binding_r1(const phase_authority_binding_r1&)=delete;
    phase_authority_binding_r1& operator=(const phase_authority_binding_r1&)=delete;
    static bool invoke(void* adapter,const request& r,const read_lease& l) noexcept {
        if(!adapter) return false;
        auto& self=*static_cast<phase_authority_binding_r1*>(adapter);
        if(self.refused_ || self.invoking_ || self.next_>3 || !self.exact(r,l)){
            self.refused_=true;
            return false;
        }
        const auto phase=static_cast<authority_phase_r1>(self.next_++);
        self.invoking_=true;
        auto decision=self.port_(self.ctx_,phase,self.admitted_,self.enrolled_);
        self.invoking_=false;
        if(decision!=authority_verdict_r1::admitted_with_effect_order) self.refused_=true;
        return !self.refused_;
    }
    [[nodiscard]] bool three_verified_phases() const noexcept {
        return next_==4 && !invoking_ && !refused_;
    }
};
} // namespace df_q03_file
#endif
