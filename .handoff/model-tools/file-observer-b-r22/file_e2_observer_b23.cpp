#include "file_observer_b_r22.h"
#include <cstring>
#include <cstdint>

#if DF_FILE_B_SCOPE_BYTES != 32
#error R23 E2 bridge must use the exact 32-byte E2 scope binding
#endif
namespace {
using namespace df::DF_FILE_B_NS;
static_assert(sizeof(ScopeId) == 32);
enum : unsigned { wire_bytes = 160 };
using CurrentFn = int (__cdecl*)(unsigned, const unsigned char*, unsigned);
struct Request {
    CurrentFn fn;
    std::array<unsigned char,wire_bytes> bytes;
};
std::uint64_t be64(const unsigned char* p) noexcept {
    std::uint64_t result{};
    for (unsigned i=0;i<8;++i) result=(result<<8)|p[i];
    return result;
}
Current check_current(void* opaque,Phase phase,const Pin&) noexcept {
    const auto& request=*static_cast<const Request*>(opaque);
    return request.fn(static_cast<unsigned>(phase),request.bytes.data(),wire_bytes)==1 ?
        Current::current_with_effect_order : Current::unavailable;
}
}
// Borrow only; no reopen, handle transfer, registration, retry, or publication.
extern "C" __declspec(dllexport) int __cdecl
df_file_e2_observe_b23(HANDLE original,const unsigned char* packed,unsigned n,CurrentFn current) noexcept {
    if(!packed || n!=wire_bytes || !current) return 0;
    Request request{current,{}};
    std::memcpy(request.bytes.data(),packed,wire_bytes);
    const auto* wire=request.bytes.data();
    Pin p{};
    std::memcpy(p.attempt.data(),wire,32);
    std::memcpy(p.generation.data(),wire+32,32);
    std::memcpy(p.lease.data(),wire+64,32);
    std::memcpy(p.file.data(),wire+96,16);
    p.volume=be64(wire+112);
    p.bytes=be64(wire+120);
    std::memcpy(p.digest.data(),wire+128,32);
    Observer once(p);
    const auto done=once.observe(original,p,check_current,&request);
    return done.state==State::observed_only && done.bytes==p.bytes && done.digest==p.digest ? 1 : 0;
}
