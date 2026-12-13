#pragma once
// Read-only forensic comparator; no path, release, consume, confirmation or dispatch API.
// q01_events is the R1 escrow, NOT claim_sql. A scan describes ONE SQLite snapshot.
#include "../sealed_store.hpp"
#if !defined(_WIN32) && !__has_include(<sqlite3.h>)
extern "C" int sqlite3_db_readonly(sqlite3*,const char*);
#endif
namespace dfq01::reconcile {
enum class finding {
 hold_unknown, hold_observer_absent, hold_old_head, hold_split,
 hold_partial, hold_spent, hold_witness, hold_release_pending, hold_takeover_pending
};
// Private integration would have to derive these from held originals, not deserialize
// them. The reservation, held resource inventory (including controller/slot or their
// explicit absence), and open-instance identity are independently pinned digests.
// A zero digest is never an assertion of absence.
struct intent {
 pin identity;
 head before;
 step target;
 evidence transition;
 hash reservation, inventory, open_instance;
};
struct view {
 hash attempt_intent;
 head externally_seen;
 hash observer_record; // hash of source bytes, not an authenticity claim
 hash cut;
};
// Exact locally expected successor; binds witness, ACK and raw terminal if present.
inline head successor(const intent& x) {
 need(edge(x.before.state,x.target) && nonzero(x.before.root));
 return extend(x.identity,x.before.root,x.target,x.transition);
}
inline hash anchor(const intent& x) {
 need(nonzero(x.reservation)&&nonzero(x.inventory)&&nonzero(x.open_instance));
 auto next=successor(x);
 bytes b={'Q','0','1','R','E','C',2};
 add(b,x.reservation);add(b,x.inventory);add(b,x.open_instance);
 put(b,static_cast<int>(x.before.state));add(b,x.before.root);
 put(b,static_cast<int>(next.state));add(b,next.root);
 return digest(b);
}
inline hash cut_digest(const view& v) {
 bytes b={'Q','0','1','C','U','T',2};
 add(b,v.attempt_intent);put(b,static_cast<int>(v.externally_seen.state));
 add(b,v.externally_seen.root);add(b,v.observer_record);
 return digest(b);
}
namespace detail {
inline bool equal(const head& x,const head& y) noexcept {
 return x.state==y.state && x.root==y.root;
}
}
// Only for a dedicated trusted main DB opened READONLY. Enforcing ownership,
// currentness, original DB/VFS identity, and bracketing under the same source lock
// are external prerequisites. A caller can forge any view: no outcome authorizes.
// The view is evidence about a held cut; it is not a claim of time continuity.
[[nodiscard]] inline finding observe(sqlite3* db,const intent& x,const view* v,const hash* retained_cut) noexcept {
 try {
  need(db && sqlite3_db_readonly(db,"main")==1 && sqlite3_get_autocommit(db));
  const auto frozen=anchor(x);
  const auto after=successor(x);
  const auto local=scan(db,x.identity); // one SELECT, exhausted and finalized
  need(sqlite3_get_autocommit(db));
  const bool initial=detail::equal(local,x.before);
  need(initial || detail::equal(local,after));
  if(!v || !nonzero(v->observer_record))return finding::hold_observer_absent;
  need(retained_cut && nonzero(*retained_cut) && v->attempt_intent==frozen &&
       v->cut==*retained_cut && cut_digest(*v)==*retained_cut);
  const bool prior=detail::equal(v->externally_seen,x.before);
  need(prior || detail::equal(v->externally_seen,after));
  if(initial!=prior)return finding::hold_split;
  if(initial)return finding::hold_old_head;
  switch(local.state){
   case step::acquired: return finding::hold_partial;
   case step::spent: return finding::hold_spent;
   case step::witnessed: return finding::hold_witness;
   case step::released: return finding::hold_release_pending;
   case step::taken: return finding::hold_takeover_pending;
   default: break;
  }
 } catch(...) {}
 return finding::hold_unknown;
}
}
