#include "file_current_r1.h"
#include <sodium.h>
#include <cstring>
namespace {
using namespace df_file_current;
constexpr std::uint8_t domain[]{'D','F','W','7','F','C','R','1'};
bool present(const pin& x) noexcept {
    for (auto c:x) if(c) return true;
    return false;
}
std::uint64_t be64(const std::uint8_t* p) noexcept {
    std::uint64_t x=0;
    for (unsigned i=0;i<8u;++i) x=(x<<8)|p[i];
    return x;
}
bool equal(const std::uint8_t* p,const pin& x) noexcept {
    return sodium_memcmp(p,x.data(),x.size())==0;
}
}

extern "C" df_file_current::verdict df_file_verify_current_r1(
    const df_file_current::expected* context,const std::uint8_t* payload,
    std::size_t payload_n,const std::uint8_t* signature,std::size_t signature_n) noexcept {
    using namespace df_file_current;
    static_assert(crypto_sign_ed25519_PUBLICKEYBYTES == 32 && crypto_sign_ed25519_BYTES == 64);
    if (!context) return verdict::unconfigured;
    const expected x=*context;
    if (!present(x.approved_public_key) || !present(x.authority_epoch) ||
        !x.minimum_ordinal || !x.trusted_now_ms) return verdict::unconfigured;
    if (!payload || !signature || payload_n!=payload_bytes || signature_n!=signature_bytes ||
        !present(x.ticket)||!present(x.attempt)||!present(x.generation)||!present(x.scope)||
        !present(x.challenge)) return verdict::malformed;
    const auto test_domain=std::memcmp(payload,domain,sizeof(domain));
    if (test_domain || payload[8]>1u) return verdict::malformed;
    for (unsigned i=9u;i<16u;++i) if(payload[i]) return verdict::malformed;
    // The caller must keep the frame immutable for this entire invocation.
    if (sodium_init()<0 || crypto_sign_ed25519_verify_detached(
        signature,payload,static_cast<unsigned long long>(payload_n),x.approved_public_key.data())!=0)
        return verdict::invalid_signature;
    if (!equal(payload+16,x.ticket)||!equal(payload+48,x.attempt)||
        !equal(payload+80,x.generation)||!equal(payload+112,x.scope)||
        !equal(payload+144,x.challenge)||!equal(payload+176,x.authority_epoch))
        return verdict::binding_mismatch;
    const std::uint64_t ordinal=be64(payload+208),start=be64(payload+216),end=be64(payload+224);
    if (ordinal<x.minimum_ordinal || !start || end<=start ||
        x.trusted_now_ms<start || x.trusted_now_ms>=end)
        return verdict::stale;
    return payload[8] ? verdict::verified_current_response : verdict::signed_denial;
}
