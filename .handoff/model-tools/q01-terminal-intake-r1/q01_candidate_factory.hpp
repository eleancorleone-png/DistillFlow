#pragma once
// Include in the SQLite owner after the pinned D1 declarations. This is
// the held-open side of a possible q15/q16 adapter, NOT a sealed provider.
// No provider symbol definitions, fallback trust, layout re-creations,
// callbacks, runtime registration, path selectors or release operation.
#include "sqlite_same_open.hpp"
#include <cstddef>
#include <type_traits>
#include <utility>

namespace df::q01::candidate {
namespace d1 = q01_commissioned::d1;

// Check the actual published D1 entry types, including noexcept, without
// calling them or substituting a definition for a missing protected store.
using acquire_fn = bool (*)(q18::lease&, d1::stamp&) noexcept;
using consume_fn = bool (*)(const d1::stamp&, const unsigned char*, std::size_t,
                             const q01cc_signed_plan&, q18::enrollment&) noexcept;
using current_fn = bool (*)(const q18::enrollment&, d1::stamp&) noexcept;
using terminal_fn = bool (*)(const d1::stamp&, const q18::enrollment&, q01_controller*) noexcept;
using finish_fn = d1::disposition (*)(int, q01_controller*&) noexcept;
static_assert(std::is_same_v<acquire_fn, decltype(&d1::sealed::acquire)>);
static_assert(std::is_same_v<consume_fn, decltype(&d1::sealed::consume)>);
static_assert(std::is_same_v<current_fn, decltype(&d1::sealed::read_current)>);
static_assert(std::is_same_v<terminal_fn, decltype(&d1::sealed::terminal)>);
static_assert(std::is_same_v<finish_fn, decltype(&d1::sealed::finish)>);

enum class phase { partial_hold, borrowed, reading, observed_only, unresolved };

// No transfer of ownership. All objects (including the original lease,
// its source.custody, the live sqlite3_stmt at its row, and the independent
// Win32 duplicate) must outlive this view. All transitions belong to the
// owner thread under its original lock. Supply a fresh authoritative stamp
// and open generation on each side of a read. This guard checks equality,
// never revocation, freshness or continuity of the transaction by itself.
template<class Lease>
class held_factory final {
    using custody_type = decltype(std::declval<const Lease&>().source.custody);
    static_assert(std::is_pointer_v<custody_type>);
    const Lease* const original;
    const custody_type custody;
    const held_main pin;
    const d1::stamp stamp;
    sqlite3_stmt* const row;
    // Counters are diagnostic vetoes, NOT row provenance. The owner must
    // prohibit counter resets and preserve the cursor throughout the read;
    // SQLite does not define VM_STEP results beyond signed 32-bit range.
    int run=0, steps=0;
    phase state=phase::partial_hold;

    bool same_cursor(const Lease& lease, const d1::stamp& now, sqlite3_stmt* cursor,
                  std::uint64_t generation) const noexcept {
        if (pin.owner!=std::this_thread::get_id() || &lease!=original || !custody ||
            lease.source.custody!=custody || !row || row!=cursor ||
            !d1::agrees(stamp,now) ||
            observe_held_main(pin,sqlite3_db_handle(row),generation)==observation::hold)
            return false;
        return sqlite3_stmt_readonly(row) && sqlite3_stmt_busy(row) &&
               sqlite3_data_count(row)>0 &&
               sqlite3_stmt_status(row,SQLITE_STMTSTATUS_RUN,0)==run &&
               sqlite3_stmt_status(row,SQLITE_STMTSTATUS_VM_STEP,0)==steps;
    }

    held_factory(const Lease& lease, const held_main& held, const d1::stamp& frozen,
                 sqlite3_stmt* cursor) noexcept
        : original(&lease), custody(lease.source.custody), pin(held), stamp(frozen), row(cursor) {
        if (!row || pin.owner!=std::this_thread::get_id()) return;
        run=sqlite3_stmt_status(row,SQLITE_STMTSTATUS_RUN,0);
        steps=sqlite3_stmt_status(row,SQLITE_STMTSTATUS_VM_STEP,0);
        if (run>0 && steps>0 && same_cursor(lease,stamp,row,pin.open_generation)) state=phase::borrowed;
    }

    phase advance(phase expected, phase next, const Lease& lease, const d1::stamp& now,
                  sqlite3_stmt* cursor, std::uint64_t generation) noexcept {
        if (state!=expected || !same_cursor(lease,now,cursor,generation)) {
            if(state!=phase::partial_hold) state=phase::unresolved;
        } else state=next;
        return state;
    }

public:
    held_factory(const held_factory&)=delete;
    held_factory& operator=(const held_factory&)=delete;
    [[nodiscard]] static held_factory bind(Lease& lease, const held_main& held,
                                           const d1::stamp& frozen, sqlite3_stmt* cursor) noexcept {
        return held_factory(lease,held,frozen,cursor);
    }
    [[nodiscard]] phase status() const noexcept {return state;}
    [[nodiscard]] phase before(const Lease& lease, const d1::stamp& now,
                               sqlite3_stmt* cursor, std::uint64_t generation) noexcept {
        return advance(phase::borrowed,phase::reading,lease,now,cursor,generation);
    }
    [[nodiscard]] phase after(const Lease& lease, const d1::stamp& now,
                              sqlite3_stmt* cursor, std::uint64_t generation) noexcept {
        return advance(phase::reading,phase::observed_only,lease,now,cursor,generation);
    }
    // No destructor side effects. A failed/partial view cannot be resumed;
    // the original holder still owes authoritative reconciliation/finish.
};
} // namespace df::q01::candidate
