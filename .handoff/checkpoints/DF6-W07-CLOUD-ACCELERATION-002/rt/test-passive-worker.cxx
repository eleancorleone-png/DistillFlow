#ifndef NOMINMAX
#define NOMINMAX
#endif
#include "joined-passive-export.h"
#include <cstdlib>
#include <iostream>
#include <limits>

#ifndef _WIN32
#error This test requires actual Windows threads and passive callback types
#endif

namespace {
constexpr GUID provider{0x12345678,0x1234,0x1234,{0x12,0x34,0x12,0x34,0x56,0x78,0x9a,0xbc}};
constexpr GUID session{0x22345678,0x1234,0x1234,{0x12,0x34,0x12,0x34,0x56,0x78,0x9a,0xbc}};
constexpr auto max64=(std::numeric_limits<std::uint64_t>::max)();

struct BoundWorker {
    df_q03_rt_passive_context_008 ctx{};
    EVENT_TRACE_LOGFILEW log{};
    HANDLE gate{};
    DWORD return_code{};
};

DWORD WINAPI run(void* raw) noexcept {
    auto& w=*static_cast<BoundWorker*>(raw);
    if (WaitForSingleObject(w.gate,5000)!=WAIT_OBJECT_0) return ERROR_TIMEOUT;
    EVENT_RECORD e{};
    e.UserContext=w.log.Context;
    e.EventHeader.ProviderId=provider;
    e.EventHeader.EventDescriptor.Id=1;
    e.EventHeader.EventDescriptor.Version=1;
    w.log.EventRecordCallback(&e);
    e.EventHeader.EventDescriptor.Id=2;
    w.log.EventRecordCallback(&e);
    if (!w.log.BufferCallback(&w.log)) return ERROR_CANCELLED;
    return w.return_code;
}

df::rt::JoinedSnapshot test_one(DWORD result) {
    using namespace df::rt;
    BoundWorker w{};
    w.return_code=result;
    wchar_t fixture[]=L"DF_W07_RT_PAYLOAD_FIXTURE_ONLY";
    if (!df_q03_rt_configure_callbacks_008(&w.ctx,&w.log,fixture,&provider,&session,max64,1,1))
        std::exit(1);
    w.ctx.other_events=max64-1; // one discarded event reaches uint64 max without overflow
    w.gate=CreateEventW(nullptr,TRUE,FALSE,nullptr);
    if (!w.gate) std::exit(2);
    DWORD id{};
    HANDLE thread=CreateThread(nullptr,0,run,&w,0,&id);
    if (!thread) { CloseHandle(w.gate); std::exit(3); }
    const RetainedWorkerPin plan{provider,session,max64,1,1,w.log.Context};
    RetainedWorkerProjection projection(thread,id,plan,w.ctx);
    auto p=projection.take();
    auto self=try_worker_snapshot(thread,GetCurrentThreadId(),w.ctx);
    DWORD other_id=1;
    while (other_id==id || other_id==GetCurrentThreadId()) ++other_id;
    auto wrong=try_worker_snapshot(thread,other_id,w.ctx);
    auto event=try_worker_snapshot(w.gate,id,w.ctx);
    if (!SetEvent(w.gate)||WaitForSingleObject(thread,8000)!=WAIT_OBJECT_0) std::exit(4);
    if (p.outcome!=WorkerSnapshot::worker_pending||p.frame||
        self.outcome!=WorkerSnapshot::worker_identity_unknown||self.frame||
        wrong.outcome!=WorkerSnapshot::worker_identity_unknown||wrong.frame||
        event.outcome!=WorkerSnapshot::worker_identity_unknown||event.frame) std::exit(5);
    auto joined=projection.take();
    auto again=projection.take();
    if (again.outcome!=WorkerSnapshot::projection_consumed||again.frame) std::exit(8);
    if (result==ERROR_SUCCESS) {
        auto swapped=plan;
        swapped.generation=max64-1;
        RetainedWorkerProjection other(thread,id,swapped,w.ctx);
        auto mismatch=other.take();
        if (mismatch.outcome!=WorkerSnapshot::worker_scope_mismatch||mismatch.frame)
            std::exit(9);
        const auto copy=w.ctx;
        RetainedWorkerProjection equal_fields(thread,id,plan,copy);
        auto wrong_context=equal_fields.take();
        if (wrong_context.outcome!=WorkerSnapshot::worker_scope_mismatch||wrong_context.frame)
            std::exit(10);
    }
    if (!CloseHandle(thread)||!CloseHandle(w.gate)) std::exit(6);
    return joined;
}
}

int main() {
    using df::rt::WorkerSnapshot;
    const auto yes=test_one(ERROR_SUCCESS);
    const auto fail=test_one(ERROR_CANCELLED);
    if (yes.outcome!=WorkerSnapshot::ready||!yes.frame||
        fail.outcome!=WorkerSnapshot::worker_failed||fail.frame) return 7;
    std::cout << *yes.frame;
    return 0;
}
