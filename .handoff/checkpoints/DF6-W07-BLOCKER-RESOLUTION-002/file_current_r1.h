#ifndef DF_FILE_CURRENT_R1_H
#define DF_FILE_CURRENT_R1_H
#include <array>
#include <cstddef>
#include <cstdint>

namespace df_file_current {
using pin=std::array<std::uint8_t,32>;
struct expected {
    pin approved_public_key{}, ticket{}, attempt{}, generation{}, scope{},
        challenge{}, authority_epoch{};
    std::uint64_t minimum_ordinal{}, trusted_now_ms{};
};
enum class verdict : std::uint32_t { unconfigured, malformed, invalid_signature,
    binding_mismatch, stale, signed_denial, verified_current_response };
inline constexpr std::size_t payload_bytes=232u, signature_bytes=64u;
// New response adapter, not an old enrollment seal or an issuer. Challenge
// is fresh per query; approved key/epoch, independent lower bound and trusted
// time MUST come from separately admitted input. Verify purely; never fund,
// fetch, advance the floor, register, or consume authorization. A verified
// response is valid only for this bound query, not durable authorization.
}
extern "C" df_file_current::verdict df_file_verify_current_r1(
    const df_file_current::expected* context,
    const std::uint8_t* payload,std::size_t payload_n,
    const std::uint8_t* signature,std::size_t signature_n) noexcept;
#endif
