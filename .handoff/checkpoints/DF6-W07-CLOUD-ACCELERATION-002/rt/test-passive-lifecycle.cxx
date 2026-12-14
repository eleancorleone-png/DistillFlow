#ifndef NOMINMAX
#define NOMINMAX
#endif
#include "terminal-lifecycle-win.h"
#include <cstdlib>
#include <iostream>
#include <initializer_list>
#include <limits>

namespace {
using namespace df::rt;
constexpr GUID provider{0x12345678,0x1234,0x1234,{0x12,0x34,0x12,0x34,0x56,0x78,0x9a,0xbc}};
constexpr GUID session{0x22345678,0x1234,0x1234,{0x12,0x34,0x12,0x34,0x56,0x78,0x9a,0xbc}};
constexpr auto max64=(std::numeric_limits<std::uint64_t>::max)();
void confirm(bool ok,int code) { if (!ok) std::exit(code); }
enum Case { process_first, stop_first, foreign_stop, close_unknown, sink_unknown,
            worker_failed, process_cancelled, premature_process, repeated_stop,
            wrong_lane_loss, callback_overflow, premature_thread, unmatched_marker };
struct Worker {
    df_q03_rt_passive_context_008 context{};
    EVENT_TRACE_LOGFILEW log{};
    HANDLE saw_progress{}, returned{}, release{};
    DWORD code{};
    bool mismatched{};
};
DWORD WINAPI simulate(void* p) noexcept {
    auto& w=*static_cast<Worker*>(p);
    EVENT_RECORD e{};
    e.UserContext=w.log.Context;
    e.EventHeader.ProviderId=provider;
    e.EventHeader.EventDescriptor.Id=w.mismatched ? USHORT{2} : USHORT{1};
    e.EventHeader.EventDescriptor.Version=1;
    w.log.EventRecordCallback(&e);
    e.EventHeader.EventDescriptor.Id=2;
    w.log.EventRecordCallback(&e);
    if (!w.log.BufferCallback(&w.log) || !SetEvent(w.saw_progress)) return ERROR_CANCELLED;
    // Emulate success return from an isolated source without adding a tail.
    // Keep the worker alive so readiness of the retained object is observable.
    if (WaitForSingleObject(w.returned,5000)!=WAIT_OBJECT_0 ||
        WaitForSingleObject(w.release,5000)!=WAIT_OBJECT_0) return ERROR_TIMEOUT;
    return w.code;
}
struct Close final : ConsumerClose {
    ListenerPin expected{};
    DWORD status{};
    int calls{};
    DWORD close(const ListenerPin& got) noexcept override {
        ++calls;
        return same_listener(expected,got) ? status : ERROR_INVALID_DATA;
    }
};
struct Sink final : TerminalSink {
    const Close& close;
    int calls{};
    std::string payload;
    bool ack{true};
    explicit Sink(const Close& c) noexcept : close(c) {}
    bool publish(TerminalCandidate c) noexcept override {
        ++calls;
        if (close.calls!=1 || !same_listener(close.expected,c.listener) ||
            c.initial.realtime_lost!=1 || c.stop.realtime_lost!=2 ||
            c.stop.file_lost!=0 || c.stop.events_lost!=7) return false;
        payload=std::move(c.frame);
        return ack;
    }
};

std::string run(Case mode) {
    Worker w{};
    wchar_t fixture[]=L"DF_W07_RT_TERMINAL_FIXTURE_ONLY";
    confirm(df_q03_rt_configure_callbacks_008(&w.context,&w.log,fixture,&provider,&session,
                                            max64,1,1)!=0,1);
    w.context.other_events=mode==callback_overflow ? max64 : max64-1;
    w.mismatched=mode==unmatched_marker;
    if (w.mismatched) w.context.other_events=0;
    w.code=mode==worker_failed ? ERROR_CANCELLED : ERROR_SUCCESS;
    w.saw_progress=CreateEventW(nullptr,TRUE,FALSE,nullptr);
    w.returned=CreateEventW(nullptr,TRUE,FALSE,nullptr);
    w.release=CreateEventW(nullptr,TRUE,FALSE,nullptr);
    confirm(w.saw_progress&&w.returned&&w.release,2);
    DWORD id{};
    HANDLE worker=CreateThread(nullptr,0,simulate,&w,0,&id);
    confirm(worker!=nullptr,3);
    const ListenerPin pin{session,max64,9}, foreign{session,max64,10};
    const RetainedWorkerPin worker_pin{provider,session,max64,1,1,w.log.Context};
    Close closer;
    closer.expected=pin;
    if (mode==close_unknown) closer.status=ERROR_INVALID_HANDLE;
    Sink sink(closer);
    sink.ack=mode!=sink_unknown;
    TerminalLifecycle life(pin,{1,0,7},worker,id,worker_pin,w.context,closer,sink);
    confirm(life.poll()==TerminalState::awaiting_stop &&
            WaitForSingleObject(w.saw_progress,5000)==WAIT_OBJECT_0,4);
    if (mode==premature_thread) {
        confirm(SetEvent(w.returned)!=0 && SetEvent(w.release)!=0 &&
                WaitForSingleObject(worker,5000)==WAIT_OBJECT_0,20);
        confirm(life.stop_enter(pin,true)==TerminalState::held,21);
    } else if (mode==premature_process) {
        confirm(life.process_return(pin,ERROR_SUCCESS)==TerminalState::held,5);
    } else {
        confirm(life.stop_enter(pin,true)==TerminalState::awaiting_stop,6);
        auto observe_process=[&] {
            confirm(SetEvent(w.returned)!=0,7);
            return life.process_return(pin,mode==process_cancelled?ERROR_CANCELLED:ERROR_SUCCESS);
        };
        auto observe_stop=[&] {
            return life.stop_return(mode==foreign_stop?foreign:pin,ERROR_SUCCESS,
                                    {2,mode==wrong_lane_loss?1UL:0UL,7});
        };
        if (mode==process_first) {
            confirm(observe_process()==TerminalState::awaiting_stop &&
                    life.poll()==TerminalState::awaiting_stop &&
                    observe_stop()==TerminalState::awaiting_worker,8);
        } else {
            const bool no_stop=(mode==foreign_stop||mode==wrong_lane_loss);
            confirm(observe_stop()==(no_stop?TerminalState::held:TerminalState::awaiting_worker),9);
            if (mode==repeated_stop) {
                confirm(observe_stop()==TerminalState::held,10);
            } else {
                confirm(observe_process()==(no_stop?TerminalState::consumed:
                     mode==process_cancelled?TerminalState::held:TerminalState::awaiting_worker),11);
            }
        }
    }
    const bool good=(mode==process_first||mode==stop_first);
    const bool valid_stop_and_process=good||mode==worker_failed||mode==close_unknown||
                                     mode==sink_unknown||mode==callback_overflow||mode==unmatched_marker;
    if (valid_stop_and_process) confirm(life.poll()==TerminalState::awaiting_worker,12);
    confirm(closer.calls==0 && sink.calls==0,13);
    confirm(SetEvent(w.returned)!=0 && SetEvent(w.release)!=0 &&
            WaitForSingleObject(worker,5000)==WAIT_OBJECT_0,14);
    confirm(life.poll()==(good?TerminalState::published_candidate:
           valid_stop_and_process?TerminalState::held:TerminalState::consumed),15);
    confirm(life.poll()==TerminalState::consumed,16);
    confirm(closer.calls==(good||mode==close_unknown||mode==sink_unknown?1:0) &&
            sink.calls==(good||mode==sink_unknown?1:0),17);
    confirm(CloseHandle(worker)!=0 && CloseHandle(w.saw_progress)!=0 &&
            CloseHandle(w.returned)!=0 && CloseHandle(w.release)!=0,18);
    return sink.payload;
}
}

int main() {
    auto frame=run(process_first);
    confirm(frame==run(stop_first) && !frame.empty(),19);
    for (auto mode:{foreign_stop,close_unknown,sink_unknown,worker_failed,
                    process_cancelled,premature_process,repeated_stop,wrong_lane_loss,
                    callback_overflow,premature_thread,unmatched_marker}) run(mode);
    std::cout<<frame;
}
