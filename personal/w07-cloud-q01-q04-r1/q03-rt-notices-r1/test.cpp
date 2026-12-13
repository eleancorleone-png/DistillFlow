#include "rt_notices.hpp"
#include <cstdio>
using namespace df6::q03::rt;
// Offline header projections. Does not purport to exercise a Windows API.
struct Header {
    struct Guid {std::uint32_t Data1; std::uint16_t Data2,Data3; std::uint8_t Data4[8];} ProviderId;
    struct Descriptor {std::uint16_t Id; std::uint8_t Opcode;} EventDescriptor;
};
constexpr Header h{{0x6a399ae0,0x4bc6,0x4de9,{0x87,0x0b,0x36,0x57,0xf8,0x94,0x7e,0x7e}},{0,33}};
#define CHECK(x) do { if(!(x)){std::fprintf(stderr,"failed at %d\n",__LINE__);return 1;} ++tests; } while(false)
int main(){
    unsigned tests=0;
    static_assert(!Notices::qualified && !Notices::evidence_of_positive_delta);
    Notices n{};
    for(unsigned i=0;i<11;++i){
        auto other=h;
        if(i==0) ++other.ProviderId.Data1;
        else if(i==1) ++other.ProviderId.Data2;
        else if(i==2) ++other.ProviderId.Data3;
        else ++other.ProviderId.Data4[i-3];
        CHECK(n.observe(other)==Kind::other);
    }
    CHECK(!n.buffer && !n.event && !n.unknown && !n.backing);
    CHECK(!n.investigate(0,0) && !n.investigate(0,1));
    CHECK(n.investigate(1,0));
    auto event=h; event.EventDescriptor={33,32};
    CHECK(n.observe(event)==Kind::event_notice && n.event==1 && !n.buffer);
    CHECK(!n.investigate(0,0));
    CHECK(n.observe(h)==Kind::buffer_notice && n.buffer==1);
    CHECK(n.investigate(3,3) && !n.investigate(3,12));
    auto backing=h; backing.EventDescriptor.Opcode=34;
    CHECK(n.observe(backing)==Kind::backing_notice && n.backing==1 && n.investigate(1,2));
    Notices x{};
    auto wrong=h; wrong.EventDescriptor={33,0};
    CHECK(x.observe(wrong)==Kind::unknown_notice && !x.buffer && x.investigate(0,1));
    Notices y{};y.buffer=UINT32_MAX;
    CHECK(y.observe(h)==Kind::buffer_notice && y.saturated && y.buffer==UINT32_MAX && y.investigate(0,1));
    std::printf("{\"scope\":\"offline_header_projections\",\"checks\":%u,\"windows_projection\":\"unverified\",\"native\":\"not_run\",\"positive_loss_proved\":false,\"qualified\":false}\n",tests);
}
