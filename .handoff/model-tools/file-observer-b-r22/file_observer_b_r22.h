#pragma once
#include <windows.h>
#include <array>
#include <atomic>
#include <cstdint>

#ifndef DF_FILE_B_NS
#define DF_FILE_B_NS file_b_r22
#endif
#ifndef DF_FILE_B_SCOPE_BYTES
#define DF_FILE_B_SCOPE_BYTES 16
#endif

namespace df::DF_FILE_B_NS {
// New in-process ABI, not the old private observer ABI or a release token.
enum class Phase { borrow, before_read, after_read };
enum class Current { unavailable, observation_only, current_with_effect_order };
enum class State { held, observed_only };
using Id = std::array<unsigned char,16>;
using ScopeId = std::array<unsigned char,DF_FILE_B_SCOPE_BYTES>;
using Hash = std::array<unsigned char,32>;
struct Pin {
    std::uint64_t volume{}, bytes{};
    Id file{};
    ScopeId attempt{}, generation{}, lease{};
    Hash digest{};
    bool operator==(const Pin&) const = default;
};
using Verify = Current(*)(void*,Phase,const Pin&) noexcept;
struct Result { State state{State::held}; std::uint64_t bytes{}; Hash digest{}; };
class Observer {
    Pin expected_;
    std::atomic_flag spent_=ATOMIC_FLAG_INIT;
public:
    explicit Observer(Pin expected) noexcept : expected_(expected) {}
    Observer(const Observer&)=delete;
    Observer& operator=(const Observer&)=delete;
    // Caller retains ownership and must guarantee independent authenticated
    // port, exclusive cursor and actual attempt-wide replay protection.
    [[nodiscard]] Result observe(HANDLE loan,const Pin& port_pin,Verify verify,void* state) noexcept;
};
}
