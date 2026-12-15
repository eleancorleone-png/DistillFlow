#pragma once
#include <exception>
#include <utility>
#include "callback-tail-win.h"

#ifdef _WIN32
namespace df::rt {
// A single-owner CloseHandle endpoint; not a trace/CloseTrace adapter.
// The controller adopts the private pipe's read end before dispatch, retains
// the exact worker while bound, and joins it before destroying this endpoint.
class RetainedPipeEnd final : public ConsumerClose {
    const ListenerPin pin_;
    HANDLE pipe_{},worker_{};
    DWORD id_{};
    bool adopted_{},closed_{};
public:
    explicit RetainedPipeEnd(ListenerPin pin) noexcept : pin_(pin) {}
    RetainedPipeEnd(const RetainedPipeEnd&)=delete;
    RetainedPipeEnd& operator=(const RetainedPipeEnd&)=delete;
    ~RetainedPipeEnd() override {
        // Out-of-band release after joined HOLD; never retry an uncertain close.
        if (pipe_ && !CloseHandle(std::exchange(pipe_,nullptr))) std::terminate();
    }
    bool adopt(HANDLE& source) noexcept {
        if (adopted_ || !source || source==INVALID_HANDLE_VALUE) return false;
        adopted_=true;
        pipe_=std::exchange(source,nullptr);
        return true;
    }
    bool bind_worker(HANDLE worker,DWORD id) noexcept {
        if (!pipe_ || worker_ || !worker || !id || GetThreadId(worker)!=id) return false;
        worker_=worker;
        id_=id;
        return true;
    }
    HANDLE borrowed() const noexcept { return pipe_; }
    bool closed() const noexcept { return closed_; }
    DWORD close(const ListenerPin& observed) noexcept override {
        if (!pipe_ || !same_listener(pin_,observed) ||
            worker_completion(worker_,id_)!=WorkerSnapshot::ready) return ERROR_INVALID_HANDLE;
        closed_=CloseHandle(std::exchange(pipe_,nullptr))!=FALSE;
        return closed_ ? ERROR_SUCCESS : ERROR_INVALID_HANDLE;
    }
};

// A bounded, private, fixture-only byte listener. No named endpoint, trace API,
// tracing session, external input selector, or live STOP path.
struct ReturnTap {
    virtual ~ReturnTap()=default;
    virtual bool observed(char kind, DWORD worker) noexcept=0;
};

class OwnedFixtureListener final : public ConsumerClose {
    ListenerPin pin_;
    ReturnTap& tap_;
    BoundTailCallbacks binding_{};
    EVENT_TRACE_LOGFILEW log_{};
    wchar_t name_[32]=L"DF_W07_RT_PIPE_FIXTURE";
    RetainedPipeEnd input_;
    HANDLE output_{}, progress_{}, pulse_{}, worker_{};
    DWORD id_{};
    enum class Phase { cold, waiting, running, drained, cancelled, failed };
    Phase phase_{Phase::cold};
    unsigned sent_{};

    static DWORD WINAPI run(void* raw) noexcept {
        return static_cast<OwnedFixtureListener*>(raw)->consume();
    }
    DWORD consume() noexcept {
        for (;;) {
            char kind{};
            DWORD n{};
            if (!ReadFile(input_.borrowed(),&kind,1,&n,nullptr)) {
                const auto error=GetLastError();
                return error==ERROR_BROKEN_PIPE ? ERROR_SUCCESS : ERROR_READ_FAULT;
            }
            if (n!=1) return ERROR_INVALID_DATA;
            // Control bytes prove a fresh turn of this exact worker, without
            // incrementing event/buffer totals or the independent return log.
            if (kind=='P') {
                if (!SetEvent(pulse_)) return ERROR_INVALID_DATA;
                continue;
            }
            if (kind=='B') {
                if (!log_.BufferCallback(&log_)) return ERROR_CANCELLED;
            } else if (kind=='M' || kind=='O') {
                EVENT_RECORD record{};
                record.UserContext=log_.Context;
                record.EventHeader.ProviderId=binding_.context().provider;
                record.EventHeader.EventDescriptor.Id=static_cast<USHORT>(kind=='M' ? 1 : 2);
                record.EventHeader.EventDescriptor.Version=1;
                log_.EventRecordCallback(&record);
            } else return ERROR_INVALID_DATA;
            // Separate dispatch observation, after return. No local snapshot
            // or callback count is sent to the independent reader.
            if (!tap_.observed(kind,GetCurrentThreadId())) return ERROR_WRITE_FAULT;
            if (kind=='B' && !SetEvent(progress_)) return ERROR_INVALID_DATA;
        }
    }
    static bool release(HANDLE& h) noexcept {
        return h && CloseHandle(std::exchange(h,nullptr))!=FALSE;
    }
public:
    OwnedFixtureListener(ListenerPin pin,ReturnTap& tap) noexcept : pin_(pin),tap_(tap),input_(pin) {}
    OwnedFixtureListener(const OwnedFixtureListener&)=delete;
    OwnedFixtureListener& operator=(const OwnedFixtureListener&)=delete;
    ~OwnedFixtureListener() override {
        // Teardown is not publication. Never let an outstanding private worker
        // outlive the context. No cancellation or forced thread termination.
        if (output_ && !release(output_)) std::terminate();
        if (worker_ && (WaitForSingleObject(worker_,5000)!=WAIT_OBJECT_0 ||
                        !release(worker_))) std::terminate();
        if (pulse_ && !release(pulse_)) std::terminate();
        if (progress_ && !release(progress_)) std::terminate();
    }
    bool start(const GUID& provider) noexcept {
        if (phase_!=Phase::cold) return false;
        phase_=Phase::failed;
        if (!binding_.configure(log_,name_,provider,pin_,1,1)) return false;
        progress_=CreateEventW(nullptr,TRUE,FALSE,nullptr);
        pulse_=CreateEventW(nullptr,FALSE,FALSE,nullptr); // auto-reset; one in-flight probe
        HANDLE read_end{},write_end{};
        if (!progress_ || !pulse_ || !CreatePipe(&read_end,&write_end,nullptr,4096)) return false;
        output_=write_end;
        if (!input_.adopt(read_end)) std::terminate();
        worker_=CreateThread(nullptr,0,run,this,0,&id_);
        if (!worker_ || !input_.bind_worker(worker_,id_)) return false;
        phase_=Phase::waiting;
        return true;
    }
    // Serialized owner only. Binding the pipe is not permission to dispatch.
    bool resume(const ListenerPin& scope) noexcept {
        if (phase_!=Phase::waiting || !same_listener(pin_,scope) ||
            worker_completion(worker_,id_)!=WorkerSnapshot::worker_pending) return false;
        phase_=Phase::running;
        return true;
    }
private:
    bool write_byte(char token) noexcept {
        if (phase_!=Phase::running || !output_ || sent_>=16) return false;
        ++sent_;
        DWORD n{};
        if (WriteFile(output_,&token,1,&n,nullptr)!=FALSE && n==1) return true;
        phase_=Phase::failed;
        return false;
    }
public:
    bool put(char token) noexcept { return token!='P' && write_byte(token); }

    bool probe(const ListenerPin& scope) noexcept {
        if (!healthy(scope)) return false;
        if (write_byte('P') && WaitForSingleObject(pulse_,2500)==WAIT_OBJECT_0 &&
            healthy(scope)) return true;
        phase_=Phase::failed; // a late answer may not satisfy a later request
        return false;
    }
    bool progress() const noexcept {
        return progress_ && WaitForSingleObject(progress_,5000)==WAIT_OBJECT_0;
    }
    bool healthy(const ListenerPin& scope) const noexcept {
        return phase_==Phase::running && same_listener(pin_,scope) &&
            WaitForSingleObject(progress_,0)==WAIT_OBJECT_0 &&
            worker_completion(worker_,id_)==WorkerSnapshot::worker_pending;
    }
    // Cancellation also joins, but can never admit close or publication.
    // A signaled thread before drain intent is an unexpected exit, even with
    // exit code zero. A failed/uncertain transition is never retried.
    bool finish(const ListenerPin& scope,bool cancel=false) noexcept {
        if (!same_listener(pin_,scope) ||
            (phase_!=Phase::running && !(cancel && phase_==Phase::waiting))) return false;
        const bool pending=cancel ?
            worker_completion(worker_,id_)==WorkerSnapshot::worker_pending : healthy(scope);
        phase_=Phase::failed;
        if (!pending || !release(output_) || WaitForSingleObject(worker_,5000)!=WAIT_OBJECT_0 ||
            worker_completion(worker_,id_)!=WorkerSnapshot::ready) return false;
        phase_=cancel ? Phase::cancelled : Phase::drained;
        return true;
    }
    DWORD close(const ListenerPin& observed) noexcept override {
        return phase_==Phase::drained ? input_.close(observed) : ERROR_INVALID_HANDLE;
    }
    bool closed() const noexcept { return input_.closed(); }
    HANDLE worker() const noexcept { return worker_; }
    DWORD id() const noexcept { return id_; }
    const BoundTailCallbacks& binding() const noexcept { return binding_; }
};
}
#endif
