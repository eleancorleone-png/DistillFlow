#pragma once
#include <windows.h>
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstring>

namespace df::file_r1 {
// Preconditions: caller obtained both SID pins from independently authenticated
// enrollment, and calls on the same thread immediately before the held-object read.
// This gate establishes only local token identity, not enrollment or independence.
enum class LocalReaderIdentity { match, invalid_sid, roles_collide, unexpected_thread_token, token_unavailable, wrong_reader };
struct SidBytes { const void* data; std::size_t size; };
struct CheckedSid {
    alignas(DWORD) std::array<BYTE, SECURITY_MAX_SID_SIZE> bytes{};
    bool load(SidBytes src) noexcept {
        if (!src.data || src.size < 8 || src.size > bytes.size()) return false;
        std::memcpy(bytes.data(), src.data, src.size);
        const auto count=bytes[1];
        return count <= SID_MAX_SUB_AUTHORITIES &&
            src.size == 8U+4U*count && IsValidSid(bytes.data()) &&
            GetLengthSid(bytes.data()) == src.size;
    }
};

[[nodiscard]] inline bool same_pinned_sid(SidBytes a, SidBytes b) noexcept {
    CheckedSid x{}, y{};
    return x.load(a) && y.load(b) && EqualSid(x.bytes.data(),y.bytes.data());
}
[[nodiscard]] inline LocalReaderIdentity verify_local_reader(SidBytes observer, SidBytes controller) noexcept {
    CheckedSid o{}, c{};
    if (!o.load(observer) || !c.load(controller)) return LocalReaderIdentity::invalid_sid;
    if (EqualSid(o.bytes.data(), c.bytes.data())) return LocalReaderIdentity::roles_collide;
    HANDLE token=nullptr;
    if (OpenThreadToken(GetCurrentThread(), TOKEN_QUERY, TRUE, &token)) {
        CloseHandle(token);
        return LocalReaderIdentity::unexpected_thread_token;
    }
    if (GetLastError()!=ERROR_NO_TOKEN) return LocalReaderIdentity::token_unavailable;
    if (!OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &token)) return LocalReaderIdentity::token_unavailable;
    alignas(TOKEN_USER) std::array<BYTE,sizeof(TOKEN_USER)+SECURITY_MAX_SID_SIZE> buf{};
    DWORD got=0;
    const BOOL ok=GetTokenInformation(token, TokenUser, buf.data(), static_cast<DWORD>(buf.size()), &got);
    CloseHandle(token);
    if (!ok || got<sizeof(TOKEN_USER) || got>buf.size()) return LocalReaderIdentity::token_unavailable;
    TOKEN_USER u{};
    std::memcpy(&u,buf.data(),sizeof(u));
    const auto begin=reinterpret_cast<std::uintptr_t>(buf.data());
    const auto pos=reinterpret_cast<std::uintptr_t>(u.User.Sid);
    if(pos<begin || pos-begin>got || got-(pos-begin)<8) return LocalReaderIdentity::token_unavailable;
    const auto offset=pos-begin;
    const std::size_t sid_size=8U+4U*buf[offset+1];
    if(sid_size>got-offset) return LocalReaderIdentity::token_unavailable;
    CheckedSid actual{};
    if(!actual.load({buf.data()+offset,sid_size})) return LocalReaderIdentity::token_unavailable;
    return EqualSid(o.bytes.data(),actual.bytes.data()) ? LocalReaderIdentity::match : LocalReaderIdentity::wrong_reader;
}
// Keep the broker-issued lease identity separate from the configured observer pin.
// The caller must authenticate lease scope, freshness and provenance first.
[[nodiscard]] inline bool verify_local_reader_lease(
    SidBytes enrolled_observer, SidBytes controller, SidBytes admitted_lease_observer) noexcept {
    return same_pinned_sid(enrolled_observer, admitted_lease_observer) &&
        verify_local_reader(enrolled_observer, controller)==LocalReaderIdentity::match;
}
}
