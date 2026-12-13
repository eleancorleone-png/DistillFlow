// TEST ONLY: fixed non-credentials, no keys or real signatures.
#include "bridge.hpp"
#include <iostream>
namespace {
using namespace dfq01;
using namespace dfq01::g20_wire_r1;
template<class T> bytes packed(const T& t){
 bytes b(sizeof t);std::memcpy(b.data(),&t,sizeof t);return b;
}
void synthetic_sid(uint8_t* x,uint8_t n){
 x[0]=1;x[1]=5;x[7]=5;x[8]=21;x[12]=n;
}
void check(){
 q01cc_signed_plan w{};q01_signed_supp s{};held_inputs f{};
 auto& t=w.record.transport;auto& g=s.grant;auto& b=f.approved;
 f.reservation={{1},{2},{3},7,8,99,150};
 t.mode=g.mode=b.mode=2;
 std::memcpy(w.record.magic,"Q01CPL01",8);std::memcpy(g.magic,"Q1HOST02",8);
 g.version=2;w.sig[0]=s.sig[0]=1; // invalid zero-S sentinel, NOT a real signature
 t.run[0]=g.run[0]=b.run[0]='T';
 t.attempt[0]=g.attempt[0]=b.attempt[0]=2;t.boot[0]=g.boot[0]=b.boot[0]=4;
 t.nonce[0]=g.nonce[0]=3;
 b.approved_plan_sha256[0]=w.record.approved_plan_sha256[0]=5;
 b.policy[0]=w.record.policy[0]=6;
 synthetic_sid(t.broker_sid,1);synthetic_sid(g.broker_sid,1);
 synthetic_sid(t.collector_sid,2);synthetic_sid(b.collector_sid,2);
 f.frequency=t.frequency=g.frequency=10;
 f.keyset[0]=t.keyset_sha256[0]=g.keyset_sha256[0]=7;
 f.runtime[0]=t.runtime_sha256[0]=g.runtime_sha256[0]=8;
 f.authority[0]=t.authority_sha256[0]=g.authority_sha256[0]=9;
 f.pair[0]=g.pair_sha256[0]=10;
 g.issued=50;g.expires=200;g.pid=1;g.broker_creation=1;
 g.broker_handle=1;g.broker_rx=2;g.broker_tx=3;
 const auto a=packed(w),c=packed(s);
 f.signed_warrant_sha256=digest(a);f.signed_supplement_sha256=digest(c);
 need(compare(f.reservation,f,a,c,1,50)==finding::consistent_bytes_only);
 need(compare(f.reservation,f,a,c,98,149)==finding::consistent_bytes_only);
 int denied_count=0;
 auto reject=[&](const held_inputs& x,const bytes& u,const bytes& v,
                 std::uint64_t tick=1,std::uint64_t qpc=100){
  need(compare(f.reservation,x,u,v,tick,qpc)==finding::hold);++denied_count;
 };
 reject(f,a,c,0);reject(f,a,c,99);reject(f,a,c,1,49);reject(f,a,c,1,150);
 auto changed=f;changed.reservation.until_qpc=201;reject(changed,a,c);
 changed=f;changed.reservation.generation=0;reject(changed,a,c);
 changed=f;changed.reservation.fence=0;reject(changed,a,c);
 changed=f;changed.reservation.binding={};reject(changed,a,c);
 changed=f;changed.reservation.attempt[15]++;reject(changed,a,c);
 changed=f;changed.reservation.challenge[12]++;reject(changed,a,c);
 changed=f;changed.keyset[0]++;reject(changed,a,c);
 changed=f;changed.runtime[0]++;reject(changed,a,c);
 changed=f;changed.authority[0]++;reject(changed,a,c);
 changed=f;changed.pair[0]++;reject(changed,a,c);
 changed=f;changed.frequency++;reject(changed,a,c);
 changed=f;changed.approved.policy[1]++;reject(changed,a,c);
 changed=f;changed.approved.boot[5]++;reject(changed,a,c);
 changed=f;changed.approved.approved_plan_sha256[0]++;reject(changed,a,c);
 changed=f;changed.approved.mode=1;reject(changed,a,c);
 auto shorter=a;shorter.pop_back();reject(f,shorter,c);
 auto longer=c;longer.push_back(0);reject(f,a,longer);
 // Confirm structural checks still reject an inconsistency even if a digest is updated.
 auto cross=s;cross.grant.nonce[2]++;changed=f;changed.signed_supplement_sha256=digest(packed(cross));
 reject(changed,a,packed(cross));
 auto wrong=w;wrong.record.transport.reserved=1;changed=f;changed.signed_warrant_sha256=digest(packed(wrong));
 reject(changed,packed(wrong),c);
 cross=s;cross.sig[0]=0;changed=f;changed.signed_supplement_sha256=digest(packed(cross));
 reject(changed,a,packed(cross));
 changed=f;changed.reservation.generation++;reject(changed,a,c);
 changed=f;changed.reservation.fence++;reject(changed,a,c);
 changed=f;changed.reservation.binding[4]++;reject(changed,a,c);
 need(denied_count==27);
 for(size_t i=0;i<a.size();++i){auto local=a;local[i]^=1;reject(f,local,c);}
 for(size_t i=0;i<c.size();++i){auto local=c;local[i]^=1;reject(f,a,local);}
 need(denied_count==851);
 std::cout<<"G20_COMPARISON_ONLY 2 "<<denied_count<<'\n';
}
}
int main(int argc,char**){
 if(argc!=1)return 64;
 try{check();return 0;}catch(...){return 72;}
}
