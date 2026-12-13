#pragma once
// NEW DF6-Q01-G20-WIRE-BRIDGE-R1. No replacement for a missing legacy header.
// Include only from a trusted, private compilation with original pinned headers.
#include "constructor_wire.h"
#include "sealed_store.hpp"
#include <type_traits>
namespace dfq01::g20_wire_r1 {
static_assert(sizeof(q01cc_signed_plan)==416 && sizeof(q01_signed_supp)==408);
static_assert(offsetof(q01cc_signed_plan,sig)==352 && offsetof(q01_signed_supp,sig)==344);
static_assert(std::is_trivially_copyable_v<q01cc_signed_plan> &&
              std::is_trivially_copyable_v<q01_signed_supp>);
enum class finding { hold, consistent_bytes_only };
// Comparison inputs from a future, separately authenticated source. Not a wire
// layout or trusted caller interface. Never take these pins from the payload.
struct held_inputs {
 pin reservation;
 q01cc_binding approved;
 hash signed_warrant_sha256, signed_supplement_sha256;
 hash keyset, runtime, authority, pair;
 std::uint64_t frequency;
};
template<size_t N> inline bool same_bytes(const uint8_t (&v)[N],const std::array<byte,N>& a){
 return std::memcmp(v,a.data(),N)==0 && nonzero(a);
}
// Local comparison only: no cryptographic verification of signatures, no
// dispatch or consumption, no issuance and no fallback authority.
[[nodiscard]] inline finding compare(const pin& frozen,const held_inputs& f,
 const bytes& warrant,const bytes& supplement,
 std::uint64_t tick,std::uint64_t qpc) noexcept {
 try{
  const auto& p=f.reservation;
  need(frozen.binding==p.binding && frozen.attempt==p.attempt && frozen.challenge==p.challenge &&
       frozen.generation==p.generation && frozen.fence==p.fence && frozen.until_tick==p.until_tick &&
       frozen.until_qpc==p.until_qpc);
  const std::uint16_t marker=1;
  need(*reinterpret_cast<const unsigned char*>(&marker)==1);
  need(warrant.size()==sizeof(q01cc_signed_plan) && supplement.size()==sizeof(q01_signed_supp));
  need(nonzero(p.binding) && p.generation && p.fence && tick && tick<p.until_tick &&
       qpc && qpc<p.until_qpc && p.until_qpc<=static_cast<std::uint64_t>(INT64_MAX));
  need(digest(warrant)==f.signed_warrant_sha256 && digest(supplement)==f.signed_supplement_sha256);
  q01cc_signed_plan w{};q01_signed_supp s{};
  std::memcpy(&w,warrant.data(),sizeof w);std::memcpy(&s,supplement.data(),sizeof s);
  const auto& tr=w.record.transport;
  const auto& g=s.grant;
  need(f.approved.mode==2 && q01cc_receipt_match(&g,&w,&f.approved) && q01s_some(s.sig,sizeof s.sig));
  need(same_bytes(tr.attempt,p.attempt) && same_bytes(tr.nonce,p.challenge));
  need(same_bytes(tr.authority_sha256,f.authority) && same_bytes(tr.keyset_sha256,f.keyset) &&
       same_bytes(tr.runtime_sha256,f.runtime) && same_bytes(g.pair_sha256,f.pair));
  need(q01cc_sid_shape(tr.broker_sid) && q01cc_sid_shape(tr.collector_sid) &&
       std::memcmp(tr.broker_sid,tr.collector_sid,sizeof tr.collector_sid)!=0);
  need(f.frequency==tr.frequency && g.issued<=qpc && p.until_qpc<=g.expires);
  return finding::consistent_bytes_only;
 }catch(...){return finding::hold;}
}
}
