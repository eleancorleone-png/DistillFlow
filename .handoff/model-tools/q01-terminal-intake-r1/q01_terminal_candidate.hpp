#pragma once
// Include after D1, D2 and the borrowed factory in the SQLite-owning TU.
// This observes a single locked read of a *projected* row, not two
// independent witnesses. No provider definition, registration or release.
// The owner supplies an already stepped, not converted, approved statement;
// metadata checks cannot prove row uniqueness, query semantics or authority.
#include "q01_candidate_factory.hpp"
#include <cstring>
#include <iterator>

namespace df::q01::candidate {
namespace d2 = q01_commissioned::d2;
using principal_type = decltype(d2::sample::principal);
struct octets {const unsigned char* data; std::size_t size;};
struct terminal_pin {
    const char* vfs_name;
    const char* table;
    // Local projection, not a product schema: attempt, keyset, generation
    // (8-byte big-endian, as in Q1WTEST1), Q01END02, raw sender ACK.
    std::array<const char*,5> columns;
    // Already verified immutable originals, not hashes computed from the row.
    // The attempt above and the nonce below are different fields.
    std::array<unsigned char,16> nonce;
    octets terminal, sender_ack;
};

namespace detail {
// A C++ sampling provider can fail while the owner holds a SQLite mutex.
// Never unwind past the noexcept boundary or reuse a previous good cut.
// A value-initialized cut always has ledger_state::unknown and no binding.
template<class Source>
[[nodiscard]] d2::sample sample_or_hold(Source& source) noexcept {
    try {return source.sample_locked();} catch(...) {return {};}
}
inline bool named(const char* got, const char* wanted) noexcept {
    return got && wanted && *wanted && std::strcmp(got,wanted)==0;
}
inline bool registered(const held_main& pin, const char* name) noexcept {
    return name && *name && pin.named_vfs && sqlite3_vfs_find(name)==pin.named_vfs &&
           named(pin.named_vfs->zName,name);
}
inline std::array<unsigned char,8> generation_bytes(std::uint64_t generation) noexcept {
    std::array<unsigned char,8> be{};
    for (std::size_t i=be.size(); i>0; --i) {
        be[i-1]=static_cast<unsigned char>(generation & 255u);
        generation>>=8;
    }
    return be;
}
inline bool matches_row(sqlite3_stmt* row, const terminal_pin& pin,
                        const principal_type& principal, std::uint64_t generation) noexcept {
    if (sqlite3_data_count(row)!=5 || !pin.terminal.data || pin.terminal.size!=116 ||
        !pin.sender_ack.data || !pin.sender_ack.size || pin.sender_ack.size>65536 ||
        pin.nonce==std::array<unsigned char,16>{} ||
        std::memcmp(pin.terminal.data,"Q01END02",8) ||
        std::memcmp(pin.terminal.data+8,pin.nonce.data(),pin.nonce.size())) return false;
    const auto be=generation_bytes(generation);
    const octets expected[]={{std::data(principal.attempt),std::size(principal.attempt)},
                             {std::data(principal.keyset_id),std::size(principal.keyset_id)},
                             {be.data(),be.size()},pin.terminal,pin.sender_ack};
    for (int i=0; i<5; ++i) {
        // Check origin, not display aliases. No computed BLOB, temp
        // shadow or implicit TEXT -> BLOB conversion.
        if (!named(sqlite3_column_database_name(row,i),"main") ||
            !named(sqlite3_column_table_name(row,i),pin.table) ||
            !named(sqlite3_column_origin_name(row,i),pin.columns[static_cast<std::size_t>(i)]) ||
            sqlite3_column_type(row,i)!=SQLITE_BLOB) return false;
        const auto* data=sqlite3_column_blob(row,i);
        if (!data || sqlite3_column_bytes(row,i)!=static_cast<int>(expected[i].size) ||
            std::memcmp(data,expected[i].data,expected[i].size)) return false;
    }
    return true;
}
} // namespace detail

// The original holder, lock, DB, registered VFS, cursor, controller,
// independent originals and authority records must outlive this call.
// Source is a compile-time owner adapter, NOT a wire type or trust source.
// sample_locked() must read fresh ledger, held-object and clock state without
// releasing the lock. The floor comes from *outside* the observed bracket.
// A consistent result is diagnostic only. Missing independent custody,
// controller, consumption floor, or authorized current history means HOLD.
template<class Lease, class Controller, class Source>
[[nodiscard]] d2::result compare_held_terminal(
        const held_main& main, Lease& lease, Controller* controller, Source& source,
        const terminal_pin originals, const d2::binding& frozen,
        const principal_type& enrolled, const d2::sample& previous,
        d2::sample* observed_end=nullptr) noexcept {
    constexpr auto hold=d2::result::hold;
    if (!controller || main.owner!=std::this_thread::get_id() ||
        !main.connection || !detail::registered(main,originals.vfs_name) ||
        main.open_generation!=frozen.open_generation || source.controller!=controller ||
        source.lease!=&lease || !source.row) return hold;
    const auto pin=main;
    const auto binding=frozen;
    const auto principal=enrolled;
    const auto floor=previous;
    auto* const row=source.row;
    auto view=held_factory<Lease>::bind(lease,pin,binding.frozen,row);
    if (view.status()!=phase::borrowed) return hold;
    const auto before=detail::sample_or_hold(source);
    // Prefix veto only: test the instantaneous pre-read cut with D2, never
    // count that alias as the post-read observation or as a new floor.
    if (source.controller!=controller || source.lease!=&lease ||
        d2::compare_held_window(binding,principal,floor,before,before)!=d2::result::consistent_only ||
        !detail::registered(pin,originals.vfs_name) ||
        view.before(lease,before.held.frozen,source.row,before.held.open_generation)!=phase::reading)
        return hold;
    const bool bytes_match=detail::matches_row(row,originals,principal,binding.frozen.generation);
    const auto after=detail::sample_or_hold(source);
    if (view.after(lease,after.held.frozen,source.row,after.held.open_generation)!=phase::observed_only ||
        !detail::registered(pin,originals.vfs_name) || source.controller!=controller ||
        source.lease!=&lease || !bytes_match) return hold;
    const auto verdict=d2::compare_held_window(binding,principal,floor,before,after);
    // Retain the observed cut, never reconstruct it from the original floor
    // or a fresh clock after returning. Only usable when verdict matches.
    if(observed_end && verdict==d2::result::consistent_only) *observed_end=after;
    return verdict;
}
} // namespace df::q01::candidate
