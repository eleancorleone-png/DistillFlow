#ifndef DF_Q03_FILE_CARRIER_008_H
#define DF_Q03_FILE_CARRIER_008_H

#include "q03_file_observer.h"
#include <array>
#include <cstdint>

namespace df_q03_file {
using identity = std::array<BYTE, 32>;
struct request {
    identity attempt{};
    identity session_generation{};
    q03file::pin expected_original{};
};
struct read_lease {
    identity lease_id{};
    identity attempt{};
    identity session_generation{};
    HANDLE original = INVALID_HANDLE_VALUE;
    alignas(void*) BYTE observer_sid[SECURITY_MAX_SID_SIZE]{};
    DWORD observer_sid_bytes = 0;
    q03file::pin original_pin{};
};
// Supplied only by a separately qualified lease source. It must authorize
// this attempt, generation, observer and exact held original; retain the
// handle, deny writers/deleters and give it an exclusive synchronous cursor
// at zero. Observing bytes does not authenticate the lease source.
// A successful acquire transfers one borrow to this callback; a failed
// acquire leaves cleanup with the source. confirm may not replace the lease.
struct custody_port {
    void* context = nullptr;
    bool (*acquire)(void*, const request&, read_lease&) noexcept = nullptr;
    bool (*confirm)(void*, const request&, const read_lease&) noexcept = nullptr;
    bool (*release)(void*, const read_lease&) noexcept = nullptr;
};
enum class result : std::uint32_t {
    invalid_input, acquire_failed, inconsistent_lease, confirm_before_failed,
    observer_refused, confirm_after_failed, release_failed, local_read_consistent
};
}
// No process/ETW launch, no file path open, no authority or receipt generated.
// A post-READ failure is not retryable on the same lease/cursor. The successful
// result is limited to local read consistency and final qualified confirmation.
extern "C" df_q03_file::result q03_file_carrier_observe_008(
    const df_q03_file::custody_port* port, const df_q03_file::request* admitted,
    BYTE* private_scratch, DWORD capacity) noexcept;

#endif
