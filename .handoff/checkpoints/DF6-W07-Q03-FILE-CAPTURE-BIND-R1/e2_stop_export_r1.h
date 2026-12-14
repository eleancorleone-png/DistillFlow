#ifndef DF_Q03_E2_STOP_EXPORT_R1_H
#define DF_Q03_E2_STOP_EXPORT_R1_H
#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#ifdef _WIN32
#include <windows.h>
#include <evntrace.h>
static_assert(sizeof(void*)==8 && sizeof(EVENT_TRACE_PROPERTIES)==120);
static_assert(sizeof(TRACE_LOGFILE_HEADER)==280);
static_assert(offsetof(EVENT_TRACE_PROPERTIES, LogFileMode)==64);
static_assert(offsetof(EVENT_TRACE_PROPERTIES, LogBuffersLost)==96);
static_assert(offsetof(EVENT_TRACE_PROPERTIES, RealTimeBuffersLost)==100);
static_assert(offsetof(TRACE_LOGFILE_HEADER, LoggerName)==56);
static_assert(offsetof(TRACE_LOGFILE_HEADER, LogFileName)==64);
static_assert(EVENT_TRACE_CONTROL_STOP==1 && EVENT_TRACE_FILE_MODE_SEQUENTIAL==1);
#endif
namespace df6::q03_file_e2_export {
using byte=std::uint8_t;
struct pair {
    std::array<byte,120> stop{};
    std::array<byte,280> header{};
};
enum class status { refused, prepared_not_sealed };
template <std::size_t N> constexpr std::uint32_t u32(const std::array<byte,N>& b, std::size_t off) noexcept {
    return std::uint32_t(b[off]) | (std::uint32_t(b[off+1])<<8) |
           (std::uint32_t(b[off+2])<<16) | (std::uint32_t(b[off+3])<<24);
}
// Consumes paired values supplied by an already authorized native controller;
// does not call STOP, read ETL, authenticate origin/labels, authorize or sign.
[[nodiscard]] inline status prepare(std::uint32_t operation, std::uint32_t api_result,
        const byte* returned_stop,std::size_t stop_size,
        const byte* observed_header,std::size_t header_size,pair& out) noexcept {
    // The output and both borrowed inputs must be disjoint.
    out={};
    if(operation!=1 || api_result!=0 || !returned_stop || !observed_header ||
       stop_size!=out.stop.size() || header_size!=out.header.size()) return status::refused;
    pair local{};
    std::copy_n(returned_stop,stop_size,local.stop.begin());
    std::copy_n(observed_header,header_size,local.header.begin());
    if(u32(local.stop,0)<local.stop.size() || u32(local.stop,64)!=1 ||
       u32(local.stop,100)!=0 || u32(local.header,32)!=1 ||
       u32(local.header,44)!=8) return status::refused;
    // E2 takes the exact returned STOP prefix, and a normalized copy of the
    // Win64 header. The two pointer values never enter the output receipt.
    std::fill_n(local.header.begin()+56,16,byte{0});
    out=local;
    return status::prepared_not_sealed;
}
#ifdef _WIN32
[[nodiscard]] inline status prepare_native(std::uint32_t operation,std::uint32_t api_result,
        const EVENT_TRACE_PROPERTIES& stop,const TRACE_LOGFILE_HEADER& hdr,pair& out) noexcept {
    return prepare(operation,api_result,reinterpret_cast<const byte*>(&stop),sizeof(stop),
                   reinterpret_cast<const byte*>(&hdr),sizeof(hdr),out);
}
#endif
}
#endif
