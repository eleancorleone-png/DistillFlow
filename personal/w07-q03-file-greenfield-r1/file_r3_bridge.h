#pragma once
// Internal x64 ABI, not a command line or a transport. The installed owner
// supplies one already-admitted synchronous sink. Never close borrowed h.
// Neither a callback result nor this unsealed frame grants authority.
#include <array>
#include <cstdint>
#include <cstring>
#include "../../.handoff/checkpoints/DF6-W07-Q03-FILE-CAPTURE-BIND-R1/e2_stop_export_r1.h"

namespace df::file_bridge {
using u8 = std::uint8_t;
using u32 = std::uint32_t;
using u64 = std::uint64_t;
using handle = std::uintptr_t;
static_assert(sizeof(handle)==8);
extern "C" {
using sink_v1 = int (*)(u32 stage, handle borrowed, const u8* frame, u32 size);
}
constexpr u32 query=1, stopped=2, closed=3, abandoned=4;
struct identity {
    u64 volume{};
    std::array<u8,16> id{};
};
template<class T> inline void le(u8* p, T value) noexcept {
    for (unsigned i=0;i<sizeof(value);++i) p[i]=static_cast<u8>(value>>(8*i));
}
inline void control(u8* p,const identity& id,u32 op,u32 rc,u64 lo,u64 hi,const u8* raw) noexcept {
    le(p,id.volume); std::memcpy(p+8,id.id.data(),16);
    le(p+24,op); le(p+28,rc); le(p+32,lo); le(p+40,hi);
    std::memcpy(p+48,raw,120);
}

// Serialize calls on the controller thread. The sink must outlive this object;
// any early exit after arming retires the pending delivery without retry.
class handoff final {
    sink_v1 sink_;
    handle borrowed_{};
    identity first_{};
    enum class phase { fresh, pending, retained, delivered, done };
    phase state_=phase::fresh;
public:
    explicit handoff(sink_v1 sink) noexcept : sink_(sink) {}
    handoff(const handoff&)=delete;
    handoff& operator=(const handoff&)=delete;
    ~handoff(){
        if(sink_ && state_!=phase::fresh && state_!=phase::done)
            (void)sink_(abandoned,0,nullptr,0);
    }
    bool before(handle h,const identity& id,u32 rc,u64 lo,u64 hi,const void* props) noexcept {
        if(state_!=phase::fresh) return false;
        state_=phase::pending;
        if(!sink_ || !h || h==UINTPTR_MAX || !id.volume || id.id==std::array<u8,16>{}
           || rc || !lo || lo>=hi || !props) return false;
        borrowed_=h; first_=id;
        std::array<u8,168> packet{};
        control(packet.data(),id,0,rc,lo,hi,static_cast<const u8*>(props));
        if(sink_(query,h,packet.data(),168)!=1) return false;
        state_=phase::retained;
        return true;
    }
    bool after(handle h,const identity& id,u32 rc,u64 lo,u64 hi,const void* props,
               const void* header,u64 bytes,const u8* digest) noexcept {
        if(state_!=phase::retained) return false;
        state_=phase::pending;
        if(h!=borrowed_ || id.volume!=first_.volume || id.id!=first_.id ||
           !lo || lo>=hi || !bytes || !digest) return false;
        namespace ex=df6::q03_file_e2_export;
        ex::pair returned{};
        if(ex::prepare(1,rc,static_cast<const u8*>(props),120,
                       static_cast<const u8*>(header),280,returned)!=ex::status::prepared_not_sealed)
            return false;
        std::array<u8,488> packet{};
        control(packet.data(),id,1,rc,lo,hi,returned.stop.data());
        std::memcpy(packet.data()+168,returned.header.data(),280);
        le(packet.data()+448,bytes); std::memcpy(packet.data()+456,digest,32);
        if(sink_(stopped,h,packet.data(),488)!=1) return false;
        state_=phase::delivered;
        return true;
    }
    bool confirm_closed() noexcept {
        if(state_!=phase::delivered) return false;
        state_=phase::pending;
        if(sink_(closed,0,nullptr,0)!=1) return false;
        state_=phase::done;
        return true;
    }
};
#ifdef _WIN32
inline identity object(const FILE_ID_INFO& id) noexcept {
    identity value{};
    value.volume=id.VolumeSerialNumber;
    std::memcpy(value.id.data(),id.FileId.Identifier,16);
    return value;
}
#endif
}
