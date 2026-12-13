// Include after unchanged provider.cpp R1.2, commissioned_d1.inc and read_window.inc.
// No public setters, context injection, runtime dispatch, identity lookup or fallback.
#include "sealed_store.hpp"
namespace q01_commissioned::d1::sealed {
namespace {
using namespace dfq01;
// Internal source boundary: declarations only. Must be linked privately to the
// enrolled authority. None of these inputs can be supplied by a fixture binary.
// Its source lock MUST span all DB/escrow/role/clock operations through handoff.
// The escrow journal is separate from the original claim_sql DB. Never replace
// native claims with this journal. A split commit is unknown; do not retry.
struct held_session {
 sqlite3* escrow{};
 pin identity{};
 head latest{};
 d2::binding bound{};
 d2::sample floor{};
 q18::enrollment admitted{};
 q18::lease* borrowed{};
 q01_controller* controller{};
 bool healthy=false;
};
held_session owner{};
}
// This class has static link dependencies, NOT a wire ABI. Every method must
// retain partials, authenticate the original endpoint and recheck held objects.
// No default impl. See README for lock/freshness/retirement obligations.
struct original_port {
 static bool retain(q18::lease&,sqlite3*&,pin&,head&,d2::binding&,evidence&) noexcept;
 static bool authenticate(const unsigned char*,size_t,const q01cc_signed_plan&,
                          q18::enrollment&,evidence&) noexcept;
 static bool consumption_floor(d2::sample&) noexcept;
 static bool sample_current(d2::sample&) noexcept;
 static bool witness(q01_controller*,evidence&) noexcept;
 static bool disposition_proof(int,q01_controller*,evidence&) noexcept;
 static bool verify_under_lock(const pin&,const head&,const head&,bool) noexcept;
 static bool confirm_head_and_effect(const pin&,const head&,const head&) noexcept;
 static bool confirm_disposition(int,q01_controller*&,const head&) noexcept;
};
namespace {
struct guard {
 bool before(head a,head b){return original_port::verify_under_lock(owner.identity,a,b,false);}
 bool recheck(head a,head b){return original_port::verify_under_lock(owner.identity,a,b,true);}
 bool after(head a,head b){return original_port::confirm_head_and_effect(owner.identity,a,b);}
};
bool update(step n,const evidence& proof) noexcept {
 guard g;head result{};
 if(!change(owner.escrow,owner.identity,owner.latest,n,proof,g,result)){
  owner.healthy=false;return false;
 }
 owner.latest=result;return true;
}
bool clocks(const q18::enrollment& principal,bool first) noexcept {
 d2::sample a{},b{};
 if(first && !original_port::consumption_floor(owner.floor))return false;
 if(!original_port::sample_current(a) || !read(owner.escrow,owner.identity,owner.latest) ||
    !original_port::sample_current(b))return false;
 if(d2::compare_held_window(owner.bound,principal,owner.floor,a,b)!=d2::result::consistent_only)
  return false;
 owner.floor=b;return true;
}
}
bool acquire(q18::lease& x,stamp& result) noexcept {
 if(owner.borrowed)return false;
 owner.borrowed=&x;
 evidence ev{};
 if(!original_port::retain(x,owner.escrow,owner.identity,owner.latest,owner.bound,ev) ||
    !complete(x) || owner.latest.state!=step::reserved || !valid(owner.bound.frozen))return false;
 const auto& h=owner.bound.frozen;
 const auto& p=owner.identity;
 const auto& tr=x.source.custody->approved.warrant.record.transport;
 if(h.generation!=p.generation || h.fence!=p.fence || h.until_tick!=p.until_tick ||
    h.until_qpc!=p.until_qpc || std::memcmp(tr.attempt,p.attempt.data(),16) ||
    std::memcmp(tr.nonce,p.challenge.data(),16) || !update(step::acquired,ev))return false;
 result=h;owner.healthy=true;return true;
}
bool consume(const stamp& stable,const unsigned char* raw,size_t count,const q01cc_signed_plan& warrant,q18::enrollment& result) noexcept {
 if(!owner.healthy || owner.latest.state!=step::acquired || !agrees(stable,owner.bound.frozen)
       || !raw || !count || count>65536)return false;
 evidence ev{};q18::enrollment projection{};
 if(!original_port::authenticate(raw,count,warrant,projection,ev) ||
    !eligible(owner.borrowed,projection) || !update(step::spent,ev) ||
    !clocks(projection,true))return false;
 owner.admitted=projection;result=projection;return true;
}
bool read_current(const q18::enrollment& e,stamp& result) noexcept {
 if(!owner.healthy || (owner.latest.state!=step::spent && owner.latest.state!=step::witnessed)
    || !exact(e,owner.admitted) || !clocks(e,false))return false;
 result=owner.bound.frozen;return true;
}
bool terminal(const stamp& stable,const q18::enrollment& e,q01_controller* controller) noexcept {
 if(!owner.healthy || !controller || !agrees(stable,owner.bound.frozen) ||
    !exact(e,owner.admitted) || owner.latest.state!=step::spent || !clocks(e,false))return false;
 evidence ev{};
 if(!original_port::witness(controller,ev) || !update(step::witnessed,ev))return false;
 owner.controller=controller;return true;
}
disposition finish(int rc,q01_controller*& controller) noexcept {
 if(!owner.healthy)return disposition::unknown;
 const bool success=rc==Q01_CLOSED_SCOPE;
 if(success && (owner.latest.state!=step::witnessed || !controller ||
    owner.controller!=controller || !clocks(owner.admitted,false)))return disposition::unknown;
 evidence ev{};
 if(!original_port::disposition_proof(rc,controller,ev) ||
    !update(success?step::released:step::taken,ev))return disposition::unknown;
 owner.healthy=false;
 if(!original_port::confirm_disposition(rc,controller,owner.latest) || controller)return disposition::unknown;
 return success?disposition::release_confirmed:disposition::takeover_confirmed;
}
}
