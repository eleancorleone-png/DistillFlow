#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define _WIN32_WINNT 0x0A00
#include "q03_file_keeper_once_r1.h"

namespace {
using namespace df_q03_file;
enum class phase { held, borrowed, retired };
struct owned_lease {
    HANDLE handle;
    read_lease lease;
    current_authority current;
    void* authority;
    keeper_outcome outcome;
    phase state = phase::held;
    unsigned confirmations = 0;
};
bool ticket_present(const identity& id) noexcept {
    for (BYTE v : id) if (v != 0) return true;
    return false;
}
bool same_ticket(const owned_lease& k, const read_lease& v) noexcept {
    return k.handle == v.original && k.lease.lease_id == v.lease_id &&
        k.lease.attempt == v.attempt && k.lease.session_generation == v.session_generation;
}
bool retire(owned_lease& k) noexcept {
    if (k.state == phase::retired) return false;
    k.state = phase::retired; // Disarm before OS close; no retry on ambiguity.
    const HANDLE h = k.handle;
    k.handle = INVALID_HANDLE_VALUE;
    k.outcome.close_called = true;
    k.outcome.closed = CloseHandle(h) != FALSE;
    if (!k.outcome.closed) k.outcome.close_error = GetLastError();
    return k.outcome.closed;
}
bool borrow(void* ctx, const request& r, read_lease& out) noexcept {
    auto& k = *static_cast<owned_lease*>(ctx);
    if (k.state != phase::held || r.attempt != k.lease.attempt ||
        r.session_generation != k.lease.session_generation ||
        !k.current(k.authority, r, k.lease)) return false;
    k.state = phase::borrowed;
    out = k.lease; // The identical owned handle remains live through RELEASE.
    return true;
}
bool confirm(void* ctx, const request& r, const read_lease& v) noexcept {
    auto& k = *static_cast<owned_lease*>(ctx);
    if (k.state != phase::borrowed || !same_ticket(k, v) || k.confirmations >= 2u)
        return false;
    ++k.confirmations;
    const bool allowed = k.current(k.authority, r, k.lease);
    if (k.confirmations == 1u && allowed) k.outcome.read_possible = true;
    return allowed;
}
bool release(void* ctx, const read_lease& v) noexcept {
    auto& k = *static_cast<owned_lease*>(ctx);
    return k.state == phase::borrowed && same_ticket(k, v) && retire(k);
}
}

extern "C" df_q03_file::keeper_outcome q03_file_keeper_observe_once_r1(
    HANDLE* transferred, const df_q03_file::request* admitted,
    const df_q03_file::read_lease* authenticated,
    df_q03_file::current_authority is_current, void* authority_context,
    BYTE* private_scratch, DWORD capacity) noexcept {
    using namespace df_q03_file;
    if (!transferred || !admitted || !authenticated || !is_current ||
        !private_scratch || capacity == 0) return {};
    const HANDLE h = *transferred;
    const request r = *admitted;
    const read_lease v = *authenticated;
    DWORD flags{};
    if (!h || h == INVALID_HANDLE_VALUE || h != v.original ||
        v.attempt != r.attempt || v.session_generation != r.session_generation ||
        !ticket_present(v.lease_id) || !ticket_present(v.attempt) ||
        !ticket_present(v.session_generation) || GetFileType(h) != FILE_TYPE_DISK ||
        !GetHandleInformation(h, &flags) || (flags & HANDLE_FLAG_INHERIT)) return {};
    owned_lease k{h, v, is_current, authority_context, {}};
    *transferred = INVALID_HANDLE_VALUE;
    k.outcome.ownership_transferred = true;
    const custody_port port{&k, borrow, confirm, release};
    k.outcome.observation = q03_file_carrier_observe_008(
        &port, &r, private_scratch, capacity);
    // The carrier releases successful borrows. On pre-borrow rejection this
    // keeper still owns the handle. Never retry a close that was attempted.
    if (k.state != phase::retired && !retire(k))
        k.outcome.observation = result::release_failed;
    return k.outcome;
}
