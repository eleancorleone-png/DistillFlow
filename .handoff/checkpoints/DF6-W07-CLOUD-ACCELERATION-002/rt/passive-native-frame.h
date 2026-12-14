#pragma once
// A passive payload, not an ETW caller or testimony that the worker joined.
#include <array>
#include <charconv>
#include <cstdint>
#include <optional>
#include <string>

namespace df::rt {
struct GuidFields {
    std::uint32_t a{};
    std::uint16_t b{}, c{};
    std::array<std::uint8_t,8> d{};
};
struct PassiveFields {
    GuidFields provider, session;
    std::uint64_t generation{}, matched{}, other{}, buffers{};
    std::uint16_t id{};
    std::uint8_t version{};
    bool bound{}, overflow{};
};
inline bool nonzero(const GuidFields& g) noexcept {
    if (g.a || g.b || g.c) return true;
    for (auto b:g.d) if (b) return true;
    return false;
}
inline void hex(std::string& out, std::uint32_t u, unsigned digits) {
    constexpr char table[]="0123456789abcdef";
    for (unsigned n=digits; n>0; --n) out.push_back(table[(u>>((n-1)*4))&15]);
}
inline void guid(std::string& out, const GuidFields& g) {
    hex(out,g.a,8);out+='-';hex(out,g.b,4);out+='-';hex(out,g.c,4);out+='-';
    hex(out,g.d[0],2);hex(out,g.d[1],2);out+='-';
    for (unsigned i=2;i<g.d.size();++i) hex(out,g.d[i],2);
}
inline void dec(std::string& out, std::uint64_t n) {
    char bytes[20]; // exactly enough for UINT64_MAX
    const auto r=std::to_chars(bytes,bytes+sizeof(bytes),n);
    out.append(bytes,r.ptr);
}

[[nodiscard]] inline std::optional<std::string> encode(const PassiveFields& v) {
    if (!v.bound || !v.generation || !nonzero(v.provider) || !nonzero(v.session))
        return std::nullopt;
    std::string out;
    out.reserve(290);
    out += "{\"providerGuid\":\"";guid(out,v.provider);
    out += "\",\"sessionGuid\":\"";guid(out,v.session);
    out += "\",\"generationU64\":\"";dec(out,v.generation);
    out += "\",\"eventId\":";dec(out,v.id);
    out += ",\"eventVersion\":";dec(out,v.version);
    out += ",\"matchedEvents\":\"";dec(out,v.matched);
    out += "\",\"otherEvents\":\"";dec(out,v.other);
    out += "\",\"bufferCallbacks\":\"";dec(out,v.buffers);
    out += "\",\"overflow\":";out += (v.overflow ? "true}" : "false}");
    return out;
}
} // namespace df::rt

#ifdef _WIN32
#include "../../DF6-W07-CONTROLLED-PROGRESS-008/q03_rt_passive_008.h"
namespace df::rt {
inline GuidFields copy_guid(const GUID& g) noexcept {
    return {g.Data1,g.Data2,g.Data3,{g.Data4[0],g.Data4[1],g.Data4[2],g.Data4[3],
                                   g.Data4[4],g.Data4[5],g.Data4[6],g.Data4[7]}};
}
// The calling observer must stop concurrent mutation and join the worker first.
// This function only copies fields from the existing native callback context.
// It does not assign WORKER_JOINED or a sampling tick.
[[nodiscard]] inline std::optional<std::string> encode_joined_context(
        const df_q03_rt_passive_context_008& s) {
    return encode({copy_guid(s.provider),copy_guid(s.session),s.generation,
                   s.matched_events,s.other_events,s.buffer_callbacks,
                   s.event_id,s.event_version,s.bound,s.overflow});
}
}
#endif
