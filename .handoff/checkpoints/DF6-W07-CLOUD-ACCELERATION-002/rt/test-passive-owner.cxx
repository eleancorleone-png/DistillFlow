#define NOMINMAX
#include "owned-listener-win.h"
#include <cstdlib>
#include <iostream>
#include <limits>
#include <sstream>

namespace {
using namespace df::rt;
constexpr GUID provider{0x12345678,0x1234,0x1234,{0x12,0x34,0x12,0x34,0x56,0x78,0x9a,0xbc}};
constexpr GUID session{0x22345678,0x1234,0x1234,{0x12,0x34,0x12,0x34,0x56,0x78,0x9a,0xbc}};
constexpr auto generation=(std::numeric_limits<std::uint64_t>::max)();
void check(bool ok,int rc) { if (!ok) std::exit(rc); }

struct Endpoint final : ReturnTap, IndependentTailReader {
    unsigned reads{};
    bool observed(char kind,DWORD thread) noexcept override {
        std::cout << kind << ' ' << thread << std::endl;
        return std::cout.good();
    }
    std::optional<TailWitness> read(const ListenerPin& pin) noexcept override {
        if (++reads!=1) return std::nullopt;
        try {
            std::cout << "READ" << std::endl;
            std::string line,scope,expected;
            if (!std::getline(std::cin,line) || line.size()>200) return std::nullopt;
            guid(expected,copy_guid(pin.session));
            TailWitness w{};
            std::istringstream in(line);
            if (!(in >> scope >> w.listener.generation >> w.listener.attempt >>
                  w.tail.callback_thread >> w.tail.event_returns >> w.tail.buffer_returns >>
                  w.tail.events_at_last_buffer >> w.application_queue_drops) ||
                  scope!=expected || !in.eof()) return std::nullopt;
            w.listener.session=pin.session;
            std::ostringstream canonical;
            canonical << scope << ' ' << w.listener.generation << ' ' << w.listener.attempt
                      << ' ' << w.tail.callback_thread << ' ' << w.tail.event_returns
                      << ' ' << w.tail.buffer_returns << ' ' << w.tail.events_at_last_buffer
                      << ' ' << w.application_queue_drops;
            if (canonical.str()!=line) return std::nullopt;
            return w;
        } catch (...) { return std::nullopt; }
    }
};
struct Sink final : TerminalSink {
    OwnedFixtureListener& owner;
    ListenerPin pin;
    unsigned publications{};
    std::string frame;
    Sink(OwnedFixtureListener& o,ListenerPin p) noexcept : owner(o),pin(p) {}
    bool publish(TerminalCandidate c) noexcept override {
        if (++publications!=1 || !owner.closed() || !same_listener(pin,c.listener) ||
            c.initial.realtime_lost!=2 || c.stop.realtime_lost!=3) return false;
        frame=std::move(c.frame);
        return true;
    }
};
}
int main(int argc,char** argv) {
    check(argc==2,1);
    const std::string key=argv[1];
    check((key.size()==1 && key>="1" && key<="9") ||
          (key.size()==2 && key>="10" && key<="17"),1);
    const auto mode=static_cast<unsigned>(std::stoul(key));
    const ListenerPin pin{session,generation,mode};
    Endpoint endpoint;
    OwnedFixtureListener owner(pin,endpoint);
    check(owner.start(provider) && !owner.start(provider),2);
    std::string scope;
    guid(scope,copy_guid(pin.session));
    scope+=" "+std::to_string(generation)+" "+key+" "+std::to_string(owner.id());
    auto reply=[&](const char* verb) { std::cout << verb << ' ' << scope << std::endl; };
    std::string command;
    auto receive=[&]() {
        command.clear();
        return std::getline(std::cin,command) && command.size()<=160;
    };
    auto cancel=[&]() {
        check(owner.finish(pin,true) && !owner.finish(pin) && !owner.resume(pin) &&
              !owner.put('M') && owner.close(pin)==ERROR_INVALID_HANDLE && !owner.closed() &&
              endpoint.reads==0,14);
        reply(command=="CANCEL "+scope ? "CANCELLED" : "REJECTED");
        return 0;
    };
    check(!owner.put('M') && !owner.healthy(pin),15);
    reply("READY");
    if (!receive() || command!="RELEASE "+scope) return cancel();
    check(owner.resume(pin) && !owner.resume(pin) && !owner.healthy(pin),16);
    reply("RELEASED");
    const auto& binding=owner.binding();
    const RetainedWorkerPin wp{provider,session,generation,1,1,&binding.context()};
    JoinedTailGate gate(binding,endpoint);
    Sink sink(owner,pin);
    TerminalLifecycle life(pin,{2,0,1},owner.worker(),owner.id(),wp,binding.context(),owner,sink,&gate);
    check(owner.put('M') && owner.put('O') && owner.put('B') && owner.progress(),3);
    check(owner.close(pin)==ERROR_INVALID_HANDLE && !owner.closed(),4);
    if (!receive() || command!="HEALTH "+scope) return cancel();
    if (mode==14) {
        // A malformed private byte makes the actual worker return prematurely.
        check(owner.put('!') && WaitForSingleObject(owner.worker(),5000)==WAIT_OBJECT_0 &&
              worker_completion(owner.worker(),owner.id())==WorkerSnapshot::worker_failed,17);
    }
    if (!owner.probe(pin)) {
        check(!owner.finish(pin) && !owner.closed() && !sink.publications && !endpoint.reads,18);
        reply("WORKER_EXIT");
        return 0;
    }
    reply("HEALTHY");
    if (!receive() || command!="DRAIN "+scope) return cancel();
    if (mode==15) return 0; // zero process exit alone is not orderly drain
    check(!owner.put('P') && owner.probe(pin) && life.stop_enter(pin,true)==TerminalState::awaiting_stop &&
          life.stop_return(pin,ERROR_SUCCESS,{3,0,1})==TerminalState::awaiting_worker &&
          life.poll()==TerminalState::awaiting_worker && endpoint.reads==0,5);
    if (mode==2 || mode==9) check(owner.put('O'),6);
    if (mode==2) check(owner.put('B'),7);
    check(owner.finish(pin) && !owner.finish(pin) && !owner.put('O'),8);
    auto foreign=pin;
    ++foreign.attempt;
    check(owner.close(foreign)==ERROR_INVALID_HANDLE && !owner.closed(),9);
    check(life.process_return(pin,ERROR_SUCCESS)==TerminalState::awaiting_worker,10);
    const bool good=mode<=2 || mode==16;
    check(life.poll()==(good?TerminalState::published_candidate:TerminalState::held) &&
          life.poll()==TerminalState::consumed,11);
    check(sink.publications==(good?1u:0u) && owner.closed()==good &&
          endpoint.reads==(mode==9?0u:1u),12);
    if (good) check(owner.close(pin)==ERROR_INVALID_HANDLE,13);
    std::cout << (good?sink.frame:"HOLD") << std::endl;
    reply(good?"DRAINED":"HELD");
    return mode==16 ? 27 : 0; // late process failure must veto even a complete frame
}
