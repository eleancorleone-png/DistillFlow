#include "file-controller.h"
#include <cstdio>
using namespace df::file_r1;
struct Fixture final:BrokerPorts {
  bool ready=true, handled=true, stop_ok=true, published=true, wrong_start=false, wrong_stop=false;
  Res reservation=Res::confirmed_held;
  Dispatch dispatch=Dispatch::confirmed_owned;
  unsigned prep=0,res=0,starts=0,capture=0,stops=0,retain=0;
  Scope* caller_pins=nullptr;
  Scope reserved_scope{},start_scope{},stop_scope{},terminal_scope{};
  bool prepare_verified_endpoints(const Scope&) noexcept override{++prep;return ready;}
  Res reserve_durable_once(const Scope& s) noexcept override{
    ++res;reserved_scope=s;
    if(caller_pins)++caller_pins->route_epoch;
    return reservation;
  }
  StartReply start_one(const Scope& s) noexcept override{++starts;start_scope=s;auto x=s;if(wrong_start)++x.route_epoch;return {dispatch,x,dispatch==Dispatch::confirmed_owned?77U:0U};}
  bool observe_same_object(const Scope&,std::uint64_t h) noexcept override{++capture;return handled&&h==77;}
  StopReply stop_owned(const Scope& s,std::uint64_t h) noexcept override{++stops;stop_scope=s;auto b=s; if(wrong_stop)++b.route_epoch;Tag d{};d[0]=3;return {stop_ok,b,h,d};}
  bool retain_controller_terminal(const Scope& s,const StopReply&) noexcept override{++retain;terminal_scope=s;return published;}
};
int main(){
  Tag t{};t[0]=1;Scope s{t,t,t,t,t,t,t,t,2};
  unsigned passed=0;
  auto c=[&](const Scope& p,Fixture* f,Stage expected,unsigned starts,unsigned stops,unsigned retained){
    const auto o=run_file_controller(f,p);
    const bool ok=o.stage==expected&&o.start_called==(starts!=0)&&o.stop_called==(stops!=0)&&
        (!f||(f->starts==starts&&f->stops==stops&&f->retain==retained));
    if(ok)++passed;
    else std::printf("FAIL case=%u state=%u\n",passed+1,static_cast<unsigned>(o.stage));
    return ok;};
  {if(!c(s,nullptr,Stage::not_bound,0,0,0))return 1;}
  {Fixture f;auto bad=s;bad.boot={};if(!c(bad,&f,Stage::invalid_pins,0,0,0))return 1;}
  {Fixture f;f.ready=false;if(!c(s,&f,Stage::not_admitted,0,0,0))return 1;}
  {Fixture f;f.reservation=Res::denied_no_commit;if(!c(s,&f,Stage::reservation_denied,0,0,0))return 1;}
  {Fixture f;f.reservation=Res::unknown;if(!c(s,&f,Stage::reservation_unverified,0,0,0))return 1;}
  {Fixture f;f.dispatch=Dispatch::rejected;if(!c(s,&f,Stage::start_rejected_held,1,0,0))return 1;}
  {Fixture f;f.dispatch=Dispatch::rejected;f.wrong_start=true;if(!c(s,&f,Stage::start_unresolved_held,1,0,0))return 1;}
  {Fixture f;f.dispatch=Dispatch::unknown;if(!c(s,&f,Stage::start_unresolved_held,1,0,0))return 1;}
  {Fixture f;f.wrong_start=true;if(!c(s,&f,Stage::start_unresolved_held,1,0,0))return 1;}
  {Fixture f;f.handled=false;if(!c(s,&f,Stage::stopped_capture_incomplete,1,1,1))return 1;}
  {Fixture f;f.stop_ok=false;if(!c(s,&f,Stage::stop_unresolved_held,1,1,0))return 1;}
  {Fixture f;f.wrong_stop=true;if(!c(s,&f,Stage::stop_unresolved_held,1,1,0))return 1;}
  {Fixture f;f.published=false;if(!c(s,&f,Stage::terminal_publication_unverified,1,1,1))return 1;}
  {Fixture f;if(!c(s,&f,Stage::stopped_pending_independent_readback,1,1,1))return 1;}
  {Fixture f;auto caller=s;f.caller_pins=&caller;
    if(!c(caller,&f,Stage::stopped_pending_independent_readback,1,1,1)||
       same(caller,s)||!same(f.reserved_scope,s)||!same(f.start_scope,s)||
       !same(f.stop_scope,s)||!same(f.terminal_scope,s))return 1;}
  std::printf("cases=%u etw=0 production_ports=0\n",passed);
}
