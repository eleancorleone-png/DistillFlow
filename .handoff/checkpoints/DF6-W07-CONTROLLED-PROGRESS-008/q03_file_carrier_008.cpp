#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define _WIN32_WINNT 0x0A00
#include "q03_file_carrier_008.h"
#include <cstring>

namespace {
using namespace df_q03_file;
bool present(const identity& v) noexcept {
    for (auto byte : v) if (byte != 0) return true;
    return false;
}
bool specified(const q03file::pin& p) noexcept {
    const FILE_ID_128 zero{};
    return p.bytes > 0 && p.id.VolumeSerialNumber != 0 &&
           std::memcmp(&p.id.FileId, &zero, sizeof(zero)) != 0 &&
           present(p.digest);
}
bool same_pin(const q03file::pin& a, const q03file::pin& b) noexcept {
    return a.bytes == b.bytes && a.digest == b.digest &&
           a.id.VolumeSerialNumber == b.id.VolumeSerialNumber &&
           std::memcmp(&a.id.FileId, &b.id.FileId, sizeof(a.id.FileId)) == 0;
}
}

extern "C" df_q03_file::result q03_file_carrier_observe_008(
    const df_q03_file::custody_port* port, const df_q03_file::request* admitted,
    BYTE* private_scratch, DWORD capacity) noexcept {
    using namespace df_q03_file;
    if (!port || !admitted || !private_scratch) return result::invalid_input;
    const custody_port p = *port;
    const request r = *admitted;
    if (!p.acquire || !p.confirm || !p.release || !present(r.attempt) ||
        !present(r.session_generation) || !specified(r.expected_original) ||
        r.expected_original.bytes > static_cast<LONGLONG>(capacity))
        return result::invalid_input;

    read_lease acquired{};
    if (!p.acquire(p.context, r, acquired)) return result::acquire_failed;
    result outcome = result::inconsistent_lease;
    const read_lease snapshot = acquired;
    alignas(void*) BYTE sid[SECURITY_MAX_SID_SIZE]{};
    std::memcpy(sid, snapshot.observer_sid, sizeof(sid));
    if (present(snapshot.lease_id) && snapshot.attempt == r.attempt &&
        snapshot.session_generation == r.session_generation &&
        snapshot.original && snapshot.original != INVALID_HANDLE_VALUE &&
        same_pin(snapshot.original_pin, r.expected_original) &&
        snapshot.observer_sid_bytes > 0 && snapshot.observer_sid_bytes <= sizeof(sid) &&
        IsValidSid(sid) && GetLengthSid(sid) == snapshot.observer_sid_bytes) {
        if (!p.confirm(p.context, r, snapshot))
            outcome = result::confirm_before_failed;
        else {
            const bool read = q03file::observe_registered_readonly(
                sid, snapshot.original, r.expected_original, private_scratch, capacity);
            const bool final = p.confirm(p.context, r, snapshot);
            outcome = !final ? result::confirm_after_failed :
                      read ? result::local_read_consistent : result::observer_refused;
        }
    }
    return p.release(p.context, snapshot) ? outcome : result::release_failed;
}
