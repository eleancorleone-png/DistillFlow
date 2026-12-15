#pragma once
// In-process *return* channel for an admitted, single-shot FILE controller.
// Never reinterpret a writer process exit or diagnostic JSON as this result.
#include "file_r3_bridge.h"
#include "../../.handoff/checkpoints/DF6-W07-Q03-FILE-COMMISSION-PREP-R1/e2_sequential_controller_r1.h"

namespace df::file_positive {
namespace bridge=df::file_bridge;
namespace e2=df6::q03_file_e2_controller;
using bridge::le;
using bridge::u8;
using bridge::u32;
using reply=std::array<u8,440>; // little-endian, caller-owned, disjoint, initially zero
inline constexpr int observed=0x46313550; // distinct from 0 and every diagnostic exit
inline constexpr int hold=29;

// Call only AFTER the original R3 closes, final checks and strict E2 join.
// Query & stop have already crossed the live borrowed-anchor sink. Echo the
// strict join's windows and exact negotiated bytes on the separate return so
// a different pair cannot be substituted between retention and closure.
[[nodiscard]] inline int publish(bridge::handoff& owner,const e2::notes& n,reply& out) noexcept {
    const auto& p=n.snapshots.stop;
    const auto& h=n.snapshots.header;
    const auto lost=e2::u32(p,96);
    if(out!=reply{} || !lost || n.initial_file_lost!=0 || n.final_file_lost!=lost ||
       n.file_loss_delta!=lost || lost!=e2::u32(h,276) || e2::u32(p,100)!=0 ||
       !owner.confirm_closed()) return hold;
    le(out.data(),static_cast<u32>(observed));
    le(out.data()+4,lost);
    le(out.data()+8,n.query_before); le(out.data()+16,n.query_after);
    le(out.data()+24,n.stop_before); le(out.data()+32,n.stop_after);
    std::memcpy(out.data()+40,p.data(),p.size());
    std::memcpy(out.data()+160,h.data(),h.size());
    return observed;
}
}
