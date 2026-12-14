#include "e2_sequential_controller_r1.h"
#include <cassert>
#include <cstdio>
using namespace df6::q03_file_e2_controller;
template<std::size_t N> void put(std::array<byte,N>& x,unsigned off,unsigned v) {
    for(unsigned i=0;i<4;++i) x[off+i]=static_cast<byte>(v>>(8*i));
}
int main() {
    unsigned checks=0;
    auto check=[&](bool v){assert(v);++checks;};
    const scope plan{{1},{2},{3},10,50};
    for(unsigned i=0;i<12;++i) {
        std::array<byte,120> baseline{},terminal{};
        std::array<byte,280> header{};
        put(baseline,0,256);put(baseline,64,1);put(baseline,92,1);baseline[24]=3;
        terminal=baseline;put(terminal,92,2);put(terminal,96,1);
        put(header,32,1);put(header,36,2);put(header,44,8);put(header,276,1);header[56]=99;
        sequential_join_once join(plan);
        const scope other={{1},{8},{3},10,50};
        if(i==8){put(baseline,96,2);}
        if(i==4){put(baseline,64,0x20801);}
        if(i==5){put(terminal,64,0x20801);}
        if(i==6){put(header,32,0x20801);}
        if(i==9){put(header,276,2);}
        if(i==11){put(terminal,96,0);put(header,276,0);}
        const bool q=join.take_query_result(plan,0,i==7?5:0,12,20,baseline);
        check(q==(i!=4&&i!=7));
        check(!join.take_query_result(plan,0,0,13,20,baseline));
        notes o{};
        const auto result=join.take_stop_result(i==3?other:plan,i==1?0:1,
            i==2?234:0,i==10?19:25,40,terminal,header,o);
        const bool good=i==0||i==11;
        check((result==outcome::observed_only_not_sealed)==good);
        if(good) {
            check(o.file_loss_delta==(i==0?1u:0u)&&o.query_before==12&&o.stop_after==40);
            check(o.snapshots.stop==terminal&&o.snapshots.header[56]==0);
        } else check(o.stop_after==0&&o.file_loss_delta==0);
        check(join.take_stop_result(plan,1,0,25,40,terminal,header,o)==outcome::refused);
    }
    std::printf("e2_query_stop_assertions=%u windows=not_run etw=false sealed=false\n",checks);
}
