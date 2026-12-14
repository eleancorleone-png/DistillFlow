#pragma once
#include <cstdint>
#include <array>
namespace df::file_r1 {
// Not a launch authorization. The future privileged broker is the sole owner
// of these ports; this library contains no Windows ETW APIs or CLI entry.
using Tag = std::array<std::uint8_t, 32>;
struct Scope {
  Tag host{},boot{},lease{},generation{},attempt{},session{},clock{},image{};
  std::uint64_t route_epoch{};
};
inline bool nonzero(const Tag& t) noexcept {
  for(auto v:t) if(v!=0)return true;
  return false;
}
inline bool valid(const Scope& s) noexcept {
  return s.route_epoch!=0 && nonzero(s.host)&&nonzero(s.boot)&&nonzero(s.lease)&&nonzero(s.generation)&&
         nonzero(s.attempt)&&nonzero(s.session)&&nonzero(s.clock)&&nonzero(s.image);
}
inline bool same(const Scope& a,const Scope& b) noexcept {
  return a.route_epoch==b.route_epoch && a.host==b.host && a.boot==b.boot && a.lease==b.lease &&
         a.generation==b.generation && a.attempt==b.attempt && a.session==b.session &&
         a.clock==b.clock && a.image==b.image;
}
enum class Res { denied_no_commit, confirmed_held, unknown };
enum class Dispatch { rejected, confirmed_owned, unknown };
enum class Stage { not_bound, invalid_pins, not_admitted, reservation_denied, reservation_unverified,
                   start_rejected_held, start_unresolved_held, stop_unresolved_held,
                   terminal_publication_unverified, stopped_capture_incomplete, stopped_pending_independent_readback };
struct StartReply {Dispatch state; Scope bound{}; std::uint64_t opaque_handle{};};
struct StopReply {bool returned_success{}; Scope bound{}; std::uint64_t opaque_handle{}; Tag raw_stop_sha{};};
struct Outcome {Stage stage; bool start_called{}; bool stop_called{}; bool terminal_stored{};};
// Production implementations must perform the authority+lease+exclusive
// durable reservation and replay check before confirmed_held, and check
// scoped authority again at use when claiming start_one. An unknown outcome
// has handling only by the original broker; never retry on these outcomes.
struct BrokerPorts {
  virtual ~BrokerPorts()=default;
  virtual bool prepare_verified_endpoints(const Scope&) noexcept=0;
  virtual Res reserve_durable_once(const Scope&) noexcept=0;
  virtual StartReply start_one(const Scope&) noexcept=0;
  virtual bool observe_same_object(const Scope&,std::uint64_t) noexcept=0;
  virtual StopReply stop_owned(const Scope&,std::uint64_t) noexcept=0;
  virtual bool retain_controller_terminal(const Scope&,const StopReply&) noexcept=0;
};
// Freeze the caller's pins for the entire synchronous lifecycle. A port may
// update caller-owned bookkeeping without changing which attempt is in flight.
inline Outcome run_file_controller(BrokerPorts* p,const Scope s) noexcept {
  if(!p)return {Stage::not_bound};
  if(!valid(s))return {Stage::invalid_pins};
  if(!p->prepare_verified_endpoints(s))return {Stage::not_admitted};
  const auto reservation=p->reserve_durable_once(s);
  if(reservation==Res::denied_no_commit)return {Stage::reservation_denied};
  if(reservation!=Res::confirmed_held)return {Stage::reservation_unverified};
  const auto start=p->start_one(s);
  // A rejection is known no-effect only for this exact attempt. An
  // unbound/wrong-attempt rejection never triggers a STOP or releases HELD.
  if(start.state==Dispatch::rejected && !start.opaque_handle && same(s,start.bound))
    return {Stage::start_rejected_held,true};
  if(start.state!=Dispatch::confirmed_owned || !start.opaque_handle || !same(s,start.bound))
    return {Stage::start_unresolved_held,true};
  const bool complete_capture=p->observe_same_object(s,start.opaque_handle);
  // Exactly one attempt with the known handle from this START, even after
  // a negative observation. Never STOP by name or query a guessed session.
  const auto stop=p->stop_owned(s,start.opaque_handle);
  if(!stop.returned_success || !same(s,stop.bound) || stop.opaque_handle!=start.opaque_handle || !nonzero(stop.raw_stop_sha))
    return {Stage::stop_unresolved_held,true,true};
  if(!p->retain_controller_terminal(s,stop))return {Stage::terminal_publication_unverified,true,true};
  return {complete_capture?Stage::stopped_pending_independent_readback:Stage::stopped_capture_incomplete,true,true,true};
}
}
