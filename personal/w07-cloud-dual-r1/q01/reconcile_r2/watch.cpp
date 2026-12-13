// Lab reader only: fixed snapshots from the R1 fixture, never product registrations.
#include "watch.hpp"
#include <filesystem>
#include <iostream>
#include <string>
using namespace dfq01;
using namespace dfq01::reconcile;
namespace {
constexpr pin example{{1},{2},{3},4,5,100,1000};
evidence record(step n){
 evidence e{};e.witness[0]=static_cast<dfq01::byte>(static_cast<int>(n)+1);
 if(n==step::witnessed){
  e.terminal.resize(116);auto& t=e.terminal;
  std::memcpy(t.data(),"Q01END02",8);
  t[8]=3;t[24]=1;t[32]=3;t[40]=4;t[72]=2;t[80]=1;t[84]=5;e.ack={1,0,3,4};
 }
 return e;
}
intent sample(step target){
 head h{};
 for(int i=0;i<(target==step::taken?2:static_cast<int>(target));i++){
  auto n=static_cast<step>(i);h=extend(example,h.root,n,record(n));
 }
 return {example,h,target,record(target),{91},{92},{93}};
}
struct connection {
 sqlite3* handle{};
 ~connection(){if(handle)sqlite3_close(handle);}
};
int check(const std::string& action) {
 namespace fs=std::filesystem;
 need(fs::current_path().filename().string().rfind("df-q01-lab-",0)==0);
 need(fs::is_regular_file(fs::symlink_status("fixture.db")) && fs::hard_link_count("fixture.db")==1);
 step n=step::acquired;
 finding target=finding::hold_partial;
 if(action=="old")target=finding::hold_old_head;
 else if(action=="spent"){n=step::spent;target=finding::hold_spent;}
 else if(action=="witness"){n=step::witnessed;target=finding::hold_witness;}
 else if(action=="release"){n=step::released;target=finding::hold_release_pending;}
 else if(action=="takeover"){n=step::taken;target=finding::hold_takeover_pending;}
 else if(action=="drift"){n=step::witnessed;target=finding::hold_unknown;}
 else if(action!="acquired")return 64;
 connection ro;
 need(sqlite3_open_v2("fixture.db",&ro.handle,1,nullptr)==0);
 auto* db=ro.handle;
 need(sqlite3_db_readonly(db,"main")==1);
 auto x=sample(n);
 auto next=successor(x);
 auto expected=action=="old"?x.before:next;
 view v{anchor(x),expected,{101},{}};
 v.cut=cut_digest(v);
 const hash retained=v.cut;
 int probes=0;
 auto test=[&](finding actual,finding wanted){need(actual==wanted);++probes;};
 constexpr auto unknown=finding::hold_unknown;
 constexpr auto absent=finding::hold_observer_absent;
 test(observe(db,x,&v,&retained),target);
 if(action!="drift"){
  test(observe(nullptr,x,&v,&retained),unknown);
  test(observe(db,x,nullptr,&retained),absent);
  auto a=v;a.observer_record={};test(observe(db,x,&a,&retained),absent);
  a=v;a.observer_record[2]++;test(observe(db,x,&a,&retained),unknown);
  a.cut=cut_digest(a);test(observe(db,x,&a,&retained),unknown);
  test(observe(db,x,&v,nullptr),unknown);
  a=v;a.externally_seen=action=="old"?next:x.before;a.cut=cut_digest(a);
  test(observe(db,x,&a,&a.cut),finding::hold_split);
  a.externally_seen.root[3]++;a.cut=cut_digest(a);
  test(observe(db,x,&a,&a.cut),unknown);
  auto reject=[&](const intent& changed){test(observe(db,changed,&v,&retained),unknown);};
  auto z=x;z.identity.attempt[8]++;reject(z);
  z=x;z.identity.challenge[8]++;reject(z);
  z=x;z.identity.binding[0]++;reject(z);
  z=x;z.identity.generation++;reject(z);
  z=x;z.identity.fence++;reject(z);
  z=x;z.identity.until_tick++;reject(z);
  z=x;z.identity.until_qpc++;reject(z);
  z=x;z.transition.witness[0]++;reject(z);
  z=x;z.reservation[0]++;reject(z);
  z=x;z.inventory[0]++;reject(z);
  z=x;z.inventory={};reject(z);
  z=x;z.open_instance[0]++;reject(z);
  z=x;z.before.root[0]++;reject(z);
  z=x;z.target=x.before.state;reject(z);
  if(n==step::witnessed){
   z=x;z.transition.ack[1]++;reject(z);
   z=x;z.transition.terminal[114]++;reject(z);
  }
  sql(db,"BEGIN");
  test(observe(db,x,&v,&retained),unknown);
  sql(db,"ROLLBACK");
 }
 need(sqlite3_close(db)==0);ro.handle=nullptr;
 std::cout<<"HOLD "<<action<<' '<<probes<<'\n';return 0;
}
}
int main(int argc,char** argv){
 if(argc!=2)return 64;
 try{return check(argv[1]);}catch(...){return 72;}
}
