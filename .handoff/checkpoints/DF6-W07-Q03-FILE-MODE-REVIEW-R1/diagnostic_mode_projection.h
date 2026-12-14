#ifndef W07_Q03_DIAGNOSTIC_MODE_PROJECTION_H
#define W07_Q03_DIAGNOSTIC_MODE_PROJECTION_H
#include <cstdint>
namespace df6::q03_mode_diagnostic {
// Classifies native returned flags without editing raw receipts. This is not
// an E2 gate. Only the explicit common controller flag observed on the native
// host is recognized; do not mask any arbitrary option or header bit.
enum class observation { hold, exact_sequential_not_qualified, shutdown_annotation_not_qualified };
inline constexpr std::uint32_t sequential=0x00000001;
inline constexpr std::uint32_t stop_on_hybrid=0x00400000;
[[nodiscard]] constexpr observation classify(std::uint32_t request_mode,
    std::uint32_t query_status,std::uint32_t query_raw,std::uint32_t stop_status,
    std::uint32_t stop_raw,std::uint32_t header_raw,bool shutdown_or_scope_ambiguous) noexcept {
    if(request_mode!=sequential || query_status!=0 || stop_status!=0 ||
       query_raw!=stop_raw || header_raw!=sequential || shutdown_or_scope_ambiguous)
      return observation::hold;
    if(query_raw==sequential) return observation::exact_sequential_not_qualified;
    if(query_raw==(sequential|stop_on_hybrid)) return observation::shutdown_annotation_not_qualified;
    return observation::hold;
}
}
#endif
