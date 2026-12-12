// D1. Compile in ONE TU after unmodified R1.2 provider.cpp, not R4c.
// No standalone entry, callback registration, DLL lookup or default provider.
// The private sealed store below is deliberately unresolved until independently
// commissioned. This file is not a release, signer, credential or wire schema.
#include <array>
#include <cstdint>
namespace q01_commissioned {
namespace d1 {
using digest=std::array<unsigned char,32>;
struct stamp {
 digest installation{},lease_id{},ledger{},observer{},db_file{},custodian{};
 std::uint64_t generation{},fence{},until_tick{},until_qpc{};
};
enum class disposition { unknown, release_confirmed, takeover_confirmed };
// Static link boundary, not a projection accepted from callers. Store must keep
// originals (including partial acquisitions) on this process's owner thread.
// Acquire requires a commissioned, protected release, same-attempt reservation,
// held files, BEGIN, DB guard, worker and authenticated observer. No path reopen.
// consume must decode exact held bytes under signed policy, atomically consume
// the reservation against the revocation fence and retain immutable originals.
// read_current must independently authenticate continuity (including DB/VFS
// open generation, immutable pathname/slot, revocation and both clock cuts).
// terminal must independently witness sender, raw ACK and Q01END02 together.
// finish must reconcile retained partials and exact controller, recheck proof at
// actual release, durably record outcome and clear slot ONLY on confirmed handoff.
// No operation may dispatch. No runtime-selectable store or fallback.
namespace sealed {
 bool acquire(q18::lease&,stamp&) noexcept;
 bool consume(const stamp&,const unsigned char*,size_t,const q01cc_signed_plan&,q18::enrollment&) noexcept;
 bool read_current(const q18::enrollment&,stamp&) noexcept;
 bool terminal(const stamp&,const q18::enrollment&,q01_controller*) noexcept;
 disposition finish(int,q01_controller*&) noexcept;
}
constexpr bool present(const digest& a){
 for(auto b:a)if(b)return true;
 return false;
}
bool valid(const stamp& a){
 return present(a.installation)&&present(a.lease_id)&&present(a.ledger)&&present(a.observer)
   &&present(a.db_file)&&present(a.custodian)&&a.observer!=a.custodian
   &&a.generation&&a.fence&&a.until_tick&&a.until_qpc;
}
bool agrees(const stamp& a,const stamp& b){
 return valid(a)&&a.installation==b.installation&&a.lease_id==b.lease_id
   &&a.ledger==b.ledger&&a.observer==b.observer&&a.db_file==b.db_file&&a.custodian==b.custodian
   &&a.generation==b.generation&&a.fence==b.fence&&a.until_tick==b.until_tick&&a.until_qpc==b.until_qpc;
}
enum class stage { cold, partial, reserved, checking, verified, active, closing, done };
struct context {
 stage step=stage::cold;
 stamp pin{};
 q18::enrollment projection{};
 const q18::lease* original{};
};
static context state;
bool eligible(const q18::lease* x,const q18::enrollment& e){
 if(!x||x!=state.original||!pinned(x)||!complete(*x)||!coherent(*x,e))return false;
 const auto& a=x->source.custody->approved;
 const auto& tr=a.warrant.record.transport;
 return state.pin.until_tick==a.until_tick&&state.pin.until_qpc==a.until_qpc
   &&same(e.keyset_id,tr.keyset_sha256)&&same(e.boot,tr.boot)&&same(e.attempt,tr.attempt)
   &&same(e.plan,a.warrant.record.approved_plan_sha256)&&same(e.policy,a.warrant.record.policy)
   &&same(a.reservation,x->source.custody->binding)&&nonzero(a.reservation)
   &&tr.mode==2&&!tr.reserved&&nonzero(tr.nonce)&&!same(e.observer_sid,tr.broker_sid)
   &&!same(e.observer_sid,tr.collector_sid);
}
bool refresh(const q18::lease* x,const q18::enrollment& e){
 stamp observed{};
 return exact(e,state.projection)&&eligible(x,e)&&sealed::read_current(e,observed)
   &&agrees(state.pin,observed)&&exact(e,state.projection)&&eligible(x,e);
}
}
int borrow(q18::lease* x){
 using namespace d1;
 if(!x||x!=s.original||s.p!=phase::poisoned||std::this_thread::get_id()!=s.owner
    ||state.step!=stage::cold)return -1;
 state.step=stage::partial;
 state.original=x;
 if(!nonzero(q01_commission_xy)||!nonzero(q14::observer_pin)||
    !sealed::acquire(*x,state.pin)||!valid(state.pin)||!complete(*x)||
    GetTickCount64()>=state.pin.until_tick)return -1;
 state.step=stage::reserved;
 return 1;
}
int verify(const q18::lease* x,const unsigned char* bytes,size_t n,const q01cc_signed_plan* w,q18::enrollment* result){
 using namespace d1;
 if(state.step!=stage::reserved||s.p!=phase::poisoned)return 0;
 state.step=stage::checking;
 if(!x||x!=state.original||!result||!bytes||!n||n>65536||!w||!pinned(x)||!complete(*x)||
    GetTickCount64()>=state.pin.until_tick||std::memcmp(w,&x->source.custody->approved.warrant,sizeof *w))return 0;
 q18::enrollment e{};
 if(!sealed::consume(state.pin,bytes,n,*w,e)||!eligible(x,e))return 0;
 state.projection=e;
 *result=e;
 state.step=stage::verified;
 return 1;
}
int live(const q18::lease* x,const q18::enrollment* e){
 using namespace d1;
 if((state.step!=stage::verified&&state.step!=stage::active)||s.p!=phase::poisoned)return 0;
 state.step=stage::checking;
 // The first call uses a stack projection; subsequent calls use the wrapper copy.
 if(!e||!refresh(x,*e))return 0;
 state.step=stage::active;
 return 1;
}
int retire(const q18::lease* x,int rc,q01_controller** slot){
 using namespace d1;
 if(!x||x!=state.original||!slot||s.p!=phase::retiring||!unchanged(x)||
    state.step==stage::cold||state.step==stage::closing||state.step==stage::done)return 0;
 const bool active=state.step==stage::active;
 state.step=stage::closing; // even an ambiguous close is never submitted again
 const bool success=rc==Q01_CLOSED_SCOPE;
 if(success&&(!active||!s.verified||!refresh(x,*s.verified)||
    !sealed::terminal(state.pin,state.projection,*slot)||!refresh(x,*s.verified)))return 0;
 const auto d=sealed::finish(rc,*slot);
 if(*slot||!(d==disposition::release_confirmed||(!success&&d==disposition::takeover_confirmed)))return 0;
 state.step=stage::done;
 return 1;
}
}
