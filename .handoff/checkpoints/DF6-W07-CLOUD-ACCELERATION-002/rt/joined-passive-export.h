#pragma once
// Windows observer-side handoff. Never creates, closes, cancels or waits on a
// tracing session. The caller retains the bound worker handle and context.
#include "passive-native-frame.h"
#include <utility>

#ifdef _WIN32
namespace df::rt {
enum class WorkerSnapshot { ready, worker_pending, worker_identity_unknown,
                            worker_outcome_unknown, worker_failed, projection_unavailable,
                            worker_scope_mismatch, projection_consumed };
struct JoinedSnapshot {
    WorkerSnapshot outcome{WorkerSnapshot::worker_outcome_unknown};
    std::optional<std::string> frame;
};

struct RetainedWorkerPin {
    GUID provider{}, session{};
    std::uint64_t generation{};
    std::uint16_t event_id{};
    std::uint8_t event_version{};
    const void* configured_context{}; // captured from the admitted log.Context; never serialized
};

[[nodiscard]] inline WorkerSnapshot worker_completion(
        HANDLE retained_worker, DWORD expected_worker) noexcept {
    if (!retained_worker || retained_worker == INVALID_HANDLE_VALUE ||
            !expected_worker || expected_worker == GetCurrentThreadId() ||
            GetThreadId(retained_worker) != expected_worker)
        return WorkerSnapshot::worker_identity_unknown;
    const auto wait = WaitForSingleObject(retained_worker, 0);
    if (wait == WAIT_TIMEOUT) return WorkerSnapshot::worker_pending;
    if (wait != WAIT_OBJECT_0) return WorkerSnapshot::worker_outcome_unknown;
    DWORD result{};
    if (!GetExitCodeThread(retained_worker, &result))
        return WorkerSnapshot::worker_outcome_unknown;
    if (result != ERROR_SUCCESS) return WorkerSnapshot::worker_failed;
    return WorkerSnapshot::ready;
}

// Legacy single-frame helper. Caller owns and retains the context and handle.
[[nodiscard]] inline JoinedSnapshot try_worker_snapshot(
        HANDLE retained_worker, DWORD expected_worker,
        const df_q03_rt_passive_context_008& context) {
    const auto state = worker_completion(retained_worker, expected_worker);
    if (state != WorkerSnapshot::ready) return {state, std::nullopt};
    auto payload = encode_joined_context(context); // first read, after join
    if (!payload) return {WorkerSnapshot::projection_unavailable, std::nullopt};
    return {WorkerSnapshot::ready, std::move(payload)};
}

// Candidate controller-to-observer seam. The controller supplies the pinned
// identifiers before dispatch; the sole observer takes one completed snapshot
// from the retained worker/context pair. No handle/path lookup or event tracing.
// A ready snapshot is not a STOP, natural drain, provenance, or acceptance.
class RetainedWorkerProjection {
    HANDLE worker_;
    DWORD worker_id_;
    const RetainedWorkerPin pin_;
    const df_q03_rt_passive_context_008& ctx_;
    bool consumed_{false};

public:
    RetainedWorkerProjection(HANDLE worker, DWORD id, const RetainedWorkerPin& pin,
                             const df_q03_rt_passive_context_008& ctx) noexcept
        : worker_(worker), worker_id_(id), pin_(pin), ctx_(ctx) {}
    RetainedWorkerProjection(HANDLE,DWORD,const RetainedWorkerPin&,
                             const df_q03_rt_passive_context_008&&) = delete;
    RetainedWorkerProjection(const RetainedWorkerProjection&) = delete;
    RetainedWorkerProjection& operator=(const RetainedWorkerProjection&) = delete;

    [[nodiscard]] JoinedSnapshot take() {
        if (consumed_) return {WorkerSnapshot::projection_consumed, std::nullopt};
        const auto state = worker_completion(worker_,worker_id_);
        if (state == WorkerSnapshot::worker_pending) return {state,std::nullopt};
        consumed_ = true; // any unambiguous or uncertain terminal attempt is one-shot
        if (state != WorkerSnapshot::ready) return {state,std::nullopt};
        if (pin_.configured_context != &ctx_ || !ctx_.bound || !IsEqualGUID(ctx_.provider,pin_.provider) ||
            !IsEqualGUID(ctx_.session,pin_.session) || ctx_.generation!=pin_.generation ||
            ctx_.event_id!=pin_.event_id || ctx_.event_version!=pin_.event_version)
            return {WorkerSnapshot::worker_scope_mismatch,std::nullopt};
        auto payload=encode_joined_context(ctx_);
        if (!payload) return {WorkerSnapshot::projection_unavailable,std::nullopt};
        return {WorkerSnapshot::ready,std::move(payload)};
    }
};
}
#endif
