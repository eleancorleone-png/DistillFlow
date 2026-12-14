#include "phase_authority_binding_r1.h"
#include <cstdio>
#include <cstdlib>
using namespace df_q03_file;
struct provider {
    unsigned count=0;
    authority_verdict_r1 verdict=authority_verdict_r1::admitted_with_effect_order;
    phase_authority_binding_r1* reenter=nullptr;
};
static authority_verdict_r1 stub(void* p,authority_phase_r1 phase,const request& r,const read_lease& l) noexcept {
    auto& c=*static_cast<provider*>(p);
    if(++c.count!=static_cast<unsigned>(phase))std::exit(3);
    if(c.reenter) {
      if(phase_authority_binding_r1::invoke(c.reenter,r,l)) std::exit(4);
    }
    return c.verdict;
}
int main(){
    unsigned n=0;
    auto check=[&](bool x){++n;if(!x){std::fprintf(stderr,"fail %u\n",n);std::exit(1);}};
    int fixture_handle=1;
    request r{};r.attempt[0]=1;r.session_generation[0]=2;r.expected_original.id.VolumeSerialNumber=3;
    r.expected_original.id.FileId.Identifier[0]=4;r.expected_original.bytes=8;r.expected_original.digest[0]=5;
    read_lease l{};l.lease_id[0]=6;l.attempt=r.attempt;l.session_generation=r.session_generation;
    l.original=&fixture_handle;l.observer_sid_bytes=8;l.observer_sid[0]=1;l.original_pin=r.expected_original;
    for(unsigned mode=0;mode<9;++mode){
      provider p{};
      phase_authority_binding_r1 g(r,l,mode==8?nullptr:stub,&p);
      if(mode==7)p.reenter=&g;
      if(mode==6)p.verdict=authority_verdict_r1::observation_only;
      auto rr=r; auto ll=l;
      if(mode==1)++ll.lease_id[0];
      if(mode==2)++ll.observer_sid[0];
      if(mode==3)++rr.session_generation[0];
      if(mode==4)++rr.expected_original.id.FileId.Identifier[0];
      if(mode==5)++ll.original_pin.digest[0];
      auto cb=&phase_authority_binding_r1::invoke;
      check(cb(&g,rr,ll)==(mode==0));
      check(cb(&g,r,l)==(mode==0));
      check(!g.three_verified_phases());
      check(cb(&g,r,l)==(mode==0));
      check(g.three_verified_phases()==(mode==0));
      check(!cb(&g,r,l));
      check(!g.three_verified_phases());
      check(p.count==(mode==0?3u:(mode==6||mode==7?1u:0u)));
    }
    std::printf("phase_binding_fixture_assertions=%u real_provider=false native_etw=false\n",n);
}
