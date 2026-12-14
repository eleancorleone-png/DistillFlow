#pragma once
// Windows observer-side handoff. Never creates, closes, cancels or waits on a
// tracing session. The caller retains the bound worker handle and context.
#include "passive-native-frame.h"
#include <utility>

#ifdef _WIN32
namespace df::rt {
enum class WorkerSnapshot { ready, worker_pending, worker_identity_unknown,
                            worker_outcome_unknown, worker_failed, projection_unavailable };
struct JoinedSnapshot {
    WorkerSnapshot outcome{WorkerSnapshot::worker_outcome_unknown};
    std::optional<std::string> frame;
};

// Call only with the immutable context owned by this exact retained worker.
// Ready means its thread terminated successfully; it says nothing about the
// native capture's STOP, natural drain, loss, evidence provenance or acceptance.
[[nodiscard]] inline JoinedSnapshot try_worker_snapshot(
        HANDLE retained_worker, DWORD expected_worker,
        const df_q03_rt_passive_context_008& context) {
    if (!retained_worker || retained_worker == INVALID_HANDLE_VALUE ||
            !expected_worker || expected_worker == GetCurrentThreadId() ||
            GetThreadId(retained_worker) != expected_worker)
        return {WorkerSnapshot::worker_identity_unknown, std::nullopt};
    const auto wait = WaitForSingleObject(retained_worker, 0);
    if (wait == WAIT_TIMEOUT) return {WorkerSnapshot::worker_pending, std::nullopt};
    if (wait != WAIT_OBJECT_0) return {WorkerSnapshot::worker_outcome_unknown, std::nullopt};
    DWORD result{};
    if (!GetExitCodeThread(retained_worker, &result))
        return {WorkerSnapshot::worker_outcome_unknown, std::nullopt};
    if (result != ERROR_SUCCESS) return {WorkerSnapshot::worker_failed, std::nullopt};
    auto payload = encode_joined_context(context); // first read, after join
    if (!payload) return {WorkerSnapshot::projection_unavailable, std::nullopt};
    return {WorkerSnapshot::ready, std::move(payload)};
}
}
#endif
