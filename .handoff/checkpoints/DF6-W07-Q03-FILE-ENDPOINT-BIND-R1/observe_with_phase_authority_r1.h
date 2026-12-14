#ifndef DF_Q03_OBSERVE_WITH_PHASE_AUTHORITY_R1_H
#define DF_Q03_OBSERVE_WITH_PHASE_AUTHORITY_R1_H
#include "phase_authority_binding_r1.h"
#include "../DF6-W07-Q03-FILE-VERIFY-R2/q03_file_anchored_terminal_reader_r3.h"

namespace df_q03_file {
// The real provider is deliberately mandatory. This composition is not an
// endpoint enrollment, launcher, trust-root selector or ETW controller.
[[nodiscard]] inline held_file_origin_r2::local_handoff observe_r3_with_phases(
        anchored_terminal_reader_r3& holder, const request& admitted,
        const read_lease& lease, qualified_authority_port_r1 approved_provider,
        void* provider_context, BYTE* scratch, DWORD capacity) noexcept {
    if(!approved_provider) return {};
    phase_authority_binding_r1 guard(admitted,lease,approved_provider,provider_context);
    auto result=holder.observe_once(admitted,lease,&phase_authority_binding_r1::invoke,
                                    &guard,scratch,capacity);
    if(!guard.three_verified_phases()) {
        // Preserve keeper failure/ownership evidence without exporting raw pin
        // as an authorized or publishable handoff.
        const auto keeper=result.keeper;
        result={};
        result.keeper=keeper;
    }
    return result;
}
} // namespace df_q03_file
#endif
