#pragma once
// R40 bounded, passive glue over R15's canonical ETW v1 properties.
// No ETW API calls, proof of authority, result promotion, or retry.
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include "controller-receipts-r15.h"

#ifdef _WIN32
#include <string_view>

namespace df::rt::r40 {
using namespace df::rt::r15;

// Retained independently from the readback bytes, by the owner of the
// same-generation StartTraceW operation. The TRACEHANDLE is an observation
// value only, never used here to call into an ongoing tracing session.
struct LoggerPin {
    Route route;
    std::wstring_view session_name;
    TRACEHANDLE trace_handle{};
};

struct Target {
    TRACEHANDLE trace_handle{};
    std::wstring_view name_arg; // Empty means the native argument was NULL.
};

struct RawWindow {
    Route route;
    std::wstring_view start_name_arg;
    TRACEHANDLE start_handle{};
    ULONG start_status{unknown};
    Block start_in{}, start_out{};
    Target query_target, stop_target;
    Block query_in{}, query_out{}, stop_in{}, stop_out{};
    ULONG query_status{unknown}, stop_status{unknown}, process_status{unknown};
    Seq stop_enter{}, stop_return{}, process_return{};
};

inline bool valid_name(std::wstring_view name) noexcept {
    return !name.empty() && name.size() <= 1024 &&
           name.find(L'\0') == std::wstring_view::npos;
}

inline bool zero_logger(const Block& block) noexcept {
    for (auto ch : block.logger)
        if (ch) return false;
    return true;
}

inline bool exact_logger(const Block& block,std::wstring_view expected) noexcept {
    // Native profile has fixed offsets and 1025 available WCHARs. We never
    // use LoggerNameOffset as an arbitrary pointer, or call wcslen on bytes
    // whose termination has not been established.
    return valid_name(expected) && block.logger[expected.size()] == L'\0' &&
           std::wstring_view(block.logger,expected.size()) == expected;
}

inline bool target_matches(const LoggerPin& pin,const Target& input) noexcept {
    return input.trace_handle ? input.trace_handle == pin.trace_handle && input.name_arg.empty()
            : valid_name(input.name_arg) && input.name_arg == pin.session_name;
}

// Call before passing a result into the R15 bridge, or on the independent
// native copy before emitting an IndependentControllerReader::Observation.
// All RawWindow fields are borrowed, frozen snapshots, not calls to execute.
// Exact case is a conservative compatibility rule, not a claim that ETW's
// lookup is case-sensitive. A wrong/empty logger is HOLD, never retarget.
inline std::optional<Window> project(const LoggerPin& pin,const RawWindow& raw) noexcept {
    if (!same(pin.route,raw.route) || !valid_name(pin.session_name) ||
        !pin.trace_handle || pin.trace_handle == static_cast<TRACEHANDLE>(-1) ||
        raw.start_status != ERROR_SUCCESS || raw.start_handle != pin.trace_handle ||
        raw.start_name_arg != pin.session_name ||
        !target_matches(pin,raw.query_target) || !target_matches(pin,raw.stop_target))
        return std::nullopt;

    const auto& listen=pin.route.listener;
    // LoggerName is copied by ETW on StartTrace and exposed in output
    // properties; require untouched zero input slots to avoid treating an
    // already-populated caller buffer as actual returned logger data.
    if (!layout(raw.start_in,listen) || !layout(raw.start_out,listen) ||
        !layout(raw.query_in,listen) || !layout(raw.query_out,listen) ||
        !layout(raw.stop_in,listen) || !layout(raw.stop_out,listen) ||
        !zero_logger(raw.start_in) || !zero_logger(raw.query_in) ||
        !zero_logger(raw.stop_in) || raw.start_out.p.LogFileMode != realtime ||
        raw.start_out.p.LogFileNameOffset != 0 ||
        !exact_logger(raw.start_out,pin.session_name) ||
        !exact_logger(raw.query_out,pin.session_name) ||
        !exact_logger(raw.stop_out,pin.session_name)) return std::nullopt;

    return Window{before(raw.start_in,listen),before(raw.query_in,listen),
                  before(raw.stop_in,listen),after(raw.query_out,listen,raw.query_status),
                  after(raw.stop_out,listen,raw.stop_status),
                  raw.stop_enter,raw.stop_return,raw.process_return,raw.process_status};
}

// A different native record/source and the independent coverage/loss bound
// must be provided by the already qualified roles. Passing the same object,
// or two matching copies, does not establish that source qualification.
inline Check check_readback(const LoggerPin& pin,const RawWindow& local,
                           const RawWindow& readback,
                           std::optional<U> max_possible_loss,U prior_closes) noexcept {
    if (&local == &readback) return Check::incomplete;
    // By-handle and by-name can denote the same session, but are not the
    // same observed call. The independent copy must retain the argument form.
    if (local.query_target.trace_handle != readback.query_target.trace_handle ||
        local.query_target.name_arg != readback.query_target.name_arg ||
        local.stop_target.trace_handle != readback.stop_target.trace_handle ||
        local.stop_target.name_arg != readback.stop_target.name_arg)
        return Check::disagree;
    const auto a=project(pin,local), b=project(pin,readback);
    return a && b ? compare(*a,*b,max_possible_loss,prior_closes) : Check::incomplete;
}
} // namespace df::rt::r40
#endif
