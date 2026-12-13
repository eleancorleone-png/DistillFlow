#pragma once
// Q03 RT: call notice.observe(record->EventHeader) on the single serial
// consumer BEFORE the private test-provider filter. No provider enablement.
// Read the counters only after the ProcessTrace worker has joined.
// https://learn.microsoft.com/en-us/windows/win32/etw/lost-event
// https://learn.microsoft.com/en-us/windows/win32/etw/rt-lostevent
// https://learn.microsoft.com/en-us/windows/win32/api/evntcons/ns-evntcons-event_header
// A GUID/opcode match is a candidate notification, not a trusted origin.
// Never add notifications to STOP counters. One notification may describe
// several losses. The mapping on this host requires actual Windows evidence.
#include <cstdint>
#include <limits>
namespace df6::q03::rt {
enum class Kind { other, event_notice, buffer_notice, backing_notice, unknown_notice };
struct Notices {
    std::uint32_t event{}, buffer{}, backing{}, unknown{};
    bool saturated{};
    static constexpr bool qualified=false;
    static constexpr bool evidence_of_positive_delta=false;
    template<class Header> Kind observe(const Header& h) noexcept {
        const auto& g=h.ProviderId;
        if(g.Data1!=0x6a399ae0u || g.Data2!=0x4bc6u || g.Data3!=0x4de9u) return Kind::other;
        constexpr std::uint8_t suffix[]={0x87,0x0b,0x36,0x57,0xf8,0x94,0x7e,0x7e};
        for(unsigned i=0;i<8;++i) if(g.Data4[i]!=suffix[i]) return Kind::other;
        const auto add=[this](std::uint32_t& n,Kind k) noexcept {
            if(n==(std::numeric_limits<std::uint32_t>::max)()) saturated=true;
            else ++n;
            return k;
        };
        switch(h.EventDescriptor.Opcode) {
            case 32:return add(event,Kind::event_notice);
            case 33:return add(buffer,Kind::buffer_notice);
            case 34:return add(backing,Kind::backing_notice);
            default:return add(unknown,Kind::unknown_notice);
        }
    }
    // One-way diagnostic veto only. False means "no discrepancy detected by
    // this check", not "all evidence is available". Existing session binding,
    // natural drain, original STOP delta, observer and readback gates still apply.
    // Input counts are RealTimeBuffersLost, never EventsLost or LogBuffersLost.
    bool investigate(std::uint32_t initial,std::uint32_t terminal) const noexcept {
        return saturated || unknown || backing || terminal<initial ||
            (buffer && terminal==initial);
    }
};
} // namespace df6::q03::rt
