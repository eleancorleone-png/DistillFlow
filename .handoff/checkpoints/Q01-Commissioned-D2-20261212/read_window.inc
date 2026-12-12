// Q01 D2. Include after the unchanged provider.cpp + commissioned_d1.inc in
// their single private TU. Pure comparison ONLY, not a verifier or authority.
// Never deserialize these structs. Only a future sealed::read_current holding
// the original process/store lock may derive the facts; caller-supplied values,
// digests without original objects, or unlocked samples cannot authorize use.
// This helper applies ONLY inside one held DB/VFS open, not across a separate
// readback open. Rebind that separately, never infer continuity from a pathname.
namespace q01_commissioned::d2 {
using d1::digest;
struct binding {
 d1::stamp frozen;
 digest reservation, warrant_record, enrollment_record, db_path, vfs_object, slot, endpoint;
 std::uint64_t open_generation;
 std::int64_t frequency;
};
struct sample {
 binding held;
 q18::enrollment principal;
 std::uint64_t tick;
 std::int64_t qpc;
 enum class ledger_state { unknown, reserved, consumed_here, revoked, ambiguous } status;
};
enum class result { hold, consistent_only };
static bool matches(const binding& a,const binding& b) noexcept {
 return d1::agrees(a.frozen,b.frozen)&&a.open_generation&&a.open_generation==b.open_generation
   &&a.frequency>0&&a.frequency==b.frequency
   &&d1::present(a.reservation)&&a.reservation==b.reservation
   &&d1::present(a.warrant_record)&&a.warrant_record==b.warrant_record
   &&d1::present(a.enrollment_record)&&a.enrollment_record==b.enrollment_record
   &&a.enrollment_record!=a.warrant_record&&d1::present(a.db_path)&&a.db_path==b.db_path
   &&d1::present(a.vfs_object)&&a.vfs_object==b.vfs_object
   &&d1::present(a.slot)&&a.slot==b.slot&&d1::present(a.endpoint)&&a.endpoint==b.endpoint;
}
// 'floor' = prior accepted read's last bracket, or independently retained
// consumption bracket. All on one owner thread, same boot and QPC domain.
// Nondecreasing clock samples need NOT be unique; they are not nonces.
[[nodiscard]] result compare_held_window(const binding& pin,const q18::enrollment& enrolled,
                                        const sample& floor,const sample& before,
                                        const sample& after) noexcept {
 constexpr auto hold=result::hold;
 if(enrolled.mode!=2||!nonzero(enrolled.attempt)||!nonzero(enrolled.boot)
    ||!nonzero(enrolled.plan)||!nonzero(enrolled.policy)||!nonzero(enrolled.keyset_id)
    ||!nonzero(enrolled.observer_image)||!nonzero(enrolled.observer_sid)
    ||enrolled.observer_point[0]!=4||pin.frozen.until_tick>enrolled.until
    ||pin.frozen.until_qpc>static_cast<std::uint64_t>(INT64_MAX))return hold;
 for(const sample* x:{&floor,&before,&after}){
  if(x->status!=sample::ledger_state::consumed_here||!exact(enrolled,x->principal)
     ||!matches(pin,x->held)||!x->tick||x->tick>=pin.frozen.until_tick
     ||x->qpc<=0||static_cast<std::uint64_t>(x->qpc)>=pin.frozen.until_qpc)return hold;
 }
 if(before.tick<floor.tick||after.tick<before.tick||
    before.qpc<floor.qpc||after.qpc<before.qpc)return hold;
 return result::consistent_only;
}
}
