// W07 / Q03_FILE / E2. C++17. No system calls, paths, live control, or authority.
// Given two immutable snapshots *after* verification of the independent seals,
// check the narrow sequential x64 V1 FILE counter profile, never grant admission.
// Not an ETL parser: header is the normalized, same-host Win64 LogfileHeader
// snapshot (two pointer slots zeroed before sealing), NOT bytes at offset 0 of an ETL.
// Neither the snapshots nor their labels authenticate themselves. The caller must
// supply authenticated scope pins separately and independently verify original
// object custody, generation continuity, STOP ownership, and full-byte hashes.
#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#ifdef _WIN32
#include <windows.h>
#include <evntrace.h>
static_assert(sizeof(void*) == 8 && sizeof(EVENT_TRACE_PROPERTIES) == 120);
static_assert(offsetof(EVENT_TRACE_PROPERTIES, LogFileMode) == 64);
static_assert(offsetof(EVENT_TRACE_PROPERTIES, EventsLost) == 88);
static_assert(offsetof(EVENT_TRACE_PROPERTIES, BuffersWritten) == 92);
static_assert(offsetof(EVENT_TRACE_PROPERTIES, LogBuffersLost) == 96);
static_assert(offsetof(EVENT_TRACE_PROPERTIES, RealTimeBuffersLost) == 100);
static_assert(sizeof(TRACE_LOGFILE_HEADER) == 280);
static_assert(offsetof(TRACE_LOGFILE_HEADER, EndTime) == 16);
static_assert(offsetof(TRACE_LOGFILE_HEADER, LogFileMode) == 32);
static_assert(offsetof(TRACE_LOGFILE_HEADER, BuffersWritten) == 36);
static_assert(offsetof(TRACE_LOGFILE_HEADER, PointerSize) == 44);
static_assert(offsetof(TRACE_LOGFILE_HEADER, EventsLost) == 48);
static_assert(offsetof(TRACE_LOGFILE_HEADER, LoggerName) == 56);
static_assert(offsetof(TRACE_LOGFILE_HEADER, LogFileName) == 64);
static_assert(offsetof(TRACE_LOGFILE_HEADER, StartTime) == 264);
static_assert(offsetof(TRACE_LOGFILE_HEADER, BuffersLost) == 276);
static_assert(EVENT_TRACE_FILE_MODE_SEQUENTIAL == 1 && EVENT_TRACE_CONTROL_STOP == 1);
#endif

namespace df6::q03_file_e2 {
using u32 = std::uint32_t;
using u64 = std::uint64_t;
template <std::size_t N> using Bytes = std::array<std::uint8_t,N>;
using Hash = Bytes<32>;
enum class Lane { none, file, rt, other };
enum class Result {
    binding_missing, binding_conflict, wrong_control, window, snapshot_conflict,
    properties, header_invalid, mode, mixed_rt, counts_disagree,
    zero_file_loss, positive_counter_consistency_only
};
struct Pins {
    Lane lane{};
    Hash run{}; // independently pinned FILE contract + host/boot + warrant + attempt
    Hash generation{}; // bound to controller start receipt and observed generation
    Hash object{}; // held volume + file ID + file generation receipt
    Hash etl{}; // independently calculated on entire retained original
    Bytes<16> session{}; // Wnode.Guid in native byte order
    u64 qpc_begin{}, qpc_end{}; // admitted capture window, single counter domain
};
struct Snapshot {
    Pins pins{};
    Hash reader{}; // external identity pin, not a declaration of independence
    u32 control{}, status{};
    u64 before_stop{}, after_stop{};
    Bytes<120> stop{}; // fixed prefix of successful ControlTraceW STOP output
    Bytes<280> header{};
};
template<std::size_t N> bool present(const Bytes<N>& d) noexcept {
    return std::any_of(d.begin(),d.end(),[](auto b){ return b != 0; });
}
template<std::size_t Off, std::size_t N> u32 word(const Bytes<N>& d) noexcept {
    static_assert(Off+4 <= N);
    return u32(d[Off]) | (u32(d[Off+1])<<8) | (u32(d[Off+2])<<16) | (u32(d[Off+3])<<24);
}
template<std::size_t Off, std::size_t N> u64 wide(const Bytes<N>& d) noexcept {
    return word<Off>(d) | (u64(word<Off+4>(d))<<32);
}
bool bound(const Pins& a,const Pins& b) noexcept {
    return a.lane==b.lane && a.run==b.run && a.generation==b.generation &&
        a.object==b.object && a.etl==b.etl && a.session==b.session &&
        a.qpc_begin==b.qpc_begin && a.qpc_end==b.qpc_end;
}
[[nodiscard]] Result reconcile(const Pins& expected, const Hash& controller,
        const Hash& observer, const Snapshot& sealed, const Snapshot& reread) noexcept {
    if (expected.lane!=Lane::file || !present(expected.run) || !present(expected.generation)
        || !present(expected.object) || !present(expected.etl) || !present(expected.session)
        || !present(controller) || !present(observer) || controller==observer)
        return Result::binding_missing;
    if (!bound(expected,sealed.pins) || !bound(expected,reread.pins)
        || sealed.reader!=controller || reread.reader!=observer) return Result::binding_conflict;
    if (sealed.control!=1 || reread.control!=1 || sealed.status!=0 || reread.status!=0)
        return Result::wrong_control;
    if (!expected.qpc_begin || expected.qpc_end>INT64_MAX || expected.qpc_begin>=expected.qpc_end
        || sealed.before_stop<expected.qpc_begin || sealed.before_stop>=sealed.after_stop
        || sealed.after_stop>expected.qpc_end || sealed.before_stop!=reread.before_stop
        || sealed.after_stop!=reread.after_stop) return Result::window;
    const auto& p=sealed.stop;
    const auto& h=sealed.header;
    if (p!=reread.stop || h!=reread.header) return Result::snapshot_conflict;
    if (word<0>(p)<120 || !std::equal(expected.session.begin(),expected.session.end(),p.begin()+24))
        return Result::properties;
    if (word<44>(h)!=8 || wide<56>(h)!=0 || wide<64>(h)!=0 ||
        !wide<264>(h) || wide<16>(h)<=wide<264>(h) || wide<16>(h)>INT64_MAX)
        return Result::header_invalid;
    // Deliberately narrow profile; HOLD other modes, don't mask unknown flags.
    if (word<64>(p)!=1 || word<32>(h)!=1) return Result::mode;
    if (word<100>(p)) return Result::mixed_rt;
    // Header total is a corroborating constraint only, NEVER a FILE source.
    if (!word<92>(p) || word<92>(p)!=word<36>(h) || word<88>(p)!=word<48>(h)
        || word<96>(p)!=word<276>(h)) return Result::counts_disagree;
    return word<96>(p)==0 ? Result::zero_file_loss : Result::positive_counter_consistency_only;
}
} // namespace df6::q03_file_e2

#ifdef DF6_FILE_E2_SELFTEST
#include <cstdio>
namespace {
using namespace df6::q03_file_e2;
using R=Result;
template<std::size_t N> void put(Bytes<N>& d,std::size_t pos,u32 n) {
    for (unsigned j=0;j<4;++j) d.at(pos+j)=std::uint8_t(n>>(8*j));
}
struct Fixture {
    Pins pin{Lane::file,{1},{2},{3},{4},{5},100,300};
    Hash controller{6},observer{7};
    Snapshot a{pin,controller,1,0,125,155}, b{};
    Fixture() {
        put(a.stop,0,1024); a.stop[24]=5; put(a.stop,64,1); put(a.stop,88,1);
        put(a.stop,92,2); put(a.stop,96,3);
        put(a.header,16,3000); put(a.header,32,1); put(a.header,36,2);
        put(a.header,44,8); put(a.header,48,1); put(a.header,264,2000); put(a.header,276,3);
        sync();
    }
    void sync() { b=a; b.reader=observer; }
    R result() const { return reconcile(pin,controller,observer,a,b); }
};
}
int main() {
    int total=0, errors=0;
    auto check=[&](Fixture f,R r){ ++total; if(f.result()!=r){ ++errors; std::printf("failed:%d\n",total); } };
    Fixture x;
    check(x,R::positive_counter_consistency_only);
    put(x.a.stop,96,0); put(x.a.header,276,0); x.sync();
    check(x,R::zero_file_loss); // EventsLost=1, BuffersWritten=2 is not a FILE positive
    put(x.a.header,276,1); x.sync(); check(x,R::counts_disagree);
    x=Fixture{}; put(x.a.stop,96,0x80000001u); put(x.a.header,276,0x80000001u);
    x.sync(); check(x,R::positive_counter_consistency_only);
    x=Fixture{}; x.pin.lane=Lane::rt; check(x,R::binding_missing);
    x=Fixture{}; x.controller=x.observer; check(x,R::binding_missing);
    x=Fixture{}; x.pin.generation={}; check(x,R::binding_missing);
    x=Fixture{}; x.b.reader=x.controller; check(x,R::binding_conflict);
    x=Fixture{}; x.a.pins.run={9}; x.sync(); check(x,R::binding_conflict);
    x=Fixture{}; x.b.pins.generation={9}; check(x,R::binding_conflict);
    x=Fixture{}; x.b.pins.object={9}; check(x,R::binding_conflict);
    x=Fixture{}; x.b.pins.etl={9}; check(x,R::binding_conflict);
    x=Fixture{}; x.b.pins.lane=Lane::other; check(x,R::binding_conflict);
    x=Fixture{}; x.a.status=234; x.sync(); check(x,R::wrong_control);
    x=Fixture{}; x.a.control=0; x.sync(); check(x,R::wrong_control);
    x=Fixture{}; x.b.before_stop++; check(x,R::window);
    x=Fixture{}; x.a.after_stop=301; x.sync(); check(x,R::window);
    x=Fixture{}; x.a.after_stop=124; x.sync(); check(x,R::window);
    for(std::size_t i=0;i<120;++i){ x=Fixture{}; x.b.stop[i]^=1; check(x,R::snapshot_conflict); }
    for(std::size_t i=0;i<280;++i){ x=Fixture{}; x.b.header[i]^=1; check(x,R::snapshot_conflict); }
    auto field=[&](bool prop, std::size_t pos,u32 v,R r){
        x=Fixture{}; if(prop) put(x.a.stop,pos,v); else put(x.a.header,pos,v);
        x.sync(); check(x,r);
    };
    field(true,0,119,R::properties); field(true,24,0,R::properties);
    field(false,44,4,R::header_invalid); field(false,16,0,R::header_invalid);
    field(false,56,1,R::header_invalid); field(false,64,1,R::header_invalid);
    field(true,64,257,R::mode); field(false,32,256,R::mode);
    field(true,100,1,R::mixed_rt); field(false,48,7,R::counts_disagree);
    field(false,36,7,R::counts_disagree); field(false,276,0,R::counts_disagree);
    std::printf("synthetic_total=%d failures=%d native=not_run qualified=false\n",total,errors);
    return errors ? 1:0;
}
#endif
