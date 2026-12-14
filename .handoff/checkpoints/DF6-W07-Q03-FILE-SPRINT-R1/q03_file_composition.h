#ifndef DF_Q03_FILE_COMPOSITION_VERIFY_R1_H
#define DF_Q03_FILE_COMPOSITION_VERIFY_R1_H
#include <optional>
#include "../DF6-W07-Q03-FILE-COMMISSION-PREP-R1/e2_sequential_controller_r1.h"
#include "../DF6-W07-Q03-FILE-ENDPOINT-BIND-R1/observe_with_phase_authority_r1.h"

namespace df_q03_file {
namespace ctrl = df6::q03_file_e2_controller;

struct returned_query_r1 {
    std::uint32_t operation{}, status{};
    ctrl::tick before{}, after{};
    std::array<BYTE,120> properties{};
};
struct returned_stop_r1 {
    std::uint32_t operation{}, status{};
    ctrl::tick before{}, after{};
    std::array<BYTE,120> properties{};
    std::array<BYTE,280> header{};
};
// Providers are mandatory, scoped and externally admitted; neither an echo of
// the supplied data nor an OBSERVED status is a valid proof. Context must not
// reenter, change or close the retained anchor/borrowed reader.
struct completion_ports_r1 {
    bool (*verify_stop)(void*,const ctrl::scope&,const ctrl::notes&,
                        const request&) noexcept = nullptr;
    bool (*bind_fresh_reader_lease)(void*,HANDLE,const request&,
                                   read_lease&) noexcept = nullptr;
    qualified_authority_port_r1 current = nullptr;
    void* context = nullptr;
};
struct observed_only_r1 {
    held_file_origin_r2::local_handoff held{};
    ctrl::notes unsealed{};
    bool complete_local_observation = false; // NOT trusted, committed or sealed
};
// One serialized per-attempt instance; caller owns an independently admitted
// anchor from before STOP until destruction. The submission is already-collected
// results only; this component never starts, queries, or stops ETW itself.
class file_composition_r1 {
    ctrl::scope scope_{};
    ctrl::sequential_join_once joined_;
    std::optional<anchored_terminal_reader_r3> retained_{std::in_place};
    bool started_ = false, armed_ = false, finished_ = false;
public:
    explicit file_composition_r1(const ctrl::scope& scope) noexcept
        : scope_(scope), joined_(scope) {}
    file_composition_r1(const file_composition_r1&) = delete;
    file_composition_r1& operator=(const file_composition_r1&) = delete;

    [[nodiscard]] bool retain_before_stop(HANDLE admitted_anchor,
                    const request&,const returned_query_r1&) noexcept;
    // Consumes once even on unknown, false or failed authorization. If a lease
    // binder refuses, R3 closes its owned reader before returning.
    // No success data should be accepted/published without independent seal(s).
    [[nodiscard]] observed_only_r1 finish_after_stop(const request&,
                   const returned_stop_r1&,const completion_ports_r1&,
                   BYTE* private_scratch,DWORD capacity) noexcept;
};
}
#endif
