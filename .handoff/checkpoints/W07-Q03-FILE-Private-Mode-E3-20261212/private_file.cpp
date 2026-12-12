// W07 Q03 FILE E3: read-only candidate for H1 private-in-process FILE.
// Build in ONE TU only (E2 is a .cpp, not an inline library). Verify E2 blob
// ec26f24503b26c1b858d85703ea12175e68f5edb externally before compiling.
// No ETW calls. No ETL decoder. No conversion to E2 or substitution in H1.
// Inputs are trusted only after independent verification of original custody,
// sealed full bytes, actual path (including any PID suffix), boot, generation,
// role enrollment and successful same-attempt STOP. This does none of that.
#ifdef DF6_FILE_E2_SELFTEST
#error Do not combine test entry points
#endif
#include "../W07-Q03-FILE-Closed-Loss-E2-20261212/reconcile.cpp"

namespace df6::q03_file_e3 {
using namespace df6::q03_file_e2;
constexpr u32 private_file = 0x00020801u, realtime = 0x100u;
#ifdef _WIN32
static_assert(private_file == (EVENT_TRACE_FILE_MODE_SEQUENTIAL |
    EVENT_TRACE_PRIVATE_LOGGER_MODE | EVENT_TRACE_PRIVATE_IN_PROC));
static_assert(realtime == EVENT_TRACE_REAL_TIME_MODE);
#endif
struct Profile {
    Pins pins{};
    Hash controller{},observer{},actual_path{}; // independent expected binding
    u32 requested_mode{};
};
struct View {
    Snapshot record{};
    Hash actual_path{}; // digest of observed resolved path, NOT requested name
};
enum class Check {
    binding, control, window, divergent, layout, real_time, mode_mismatch,
    other_mode, inconsistent, no_file_loss, counter_consistent_only
};
struct Reading {
    Check check;
    u32 stop_mode,header_mode,reread_stop_mode,reread_header_mode;
    // Raw diagnostics even on rejection. Never use independently as evidence.
    u32 events_lost,log_buffers_lost,realtime_buffers_lost,header_total;
    static constexpr bool qualified=false, release=false;
};
[[nodiscard]] Reading inspect(const Profile& e,const View& first,const View& second) noexcept {
    const auto& a=first.record;
    const auto& b=second.record;
    const auto& p=a.stop;
    const auto& h=a.header; // E2 normalized Win64 header snapshot, not raw ETL
    const auto& k=e.pins;
    const u32 m=word<64>(p), n=word<32>(h);
    const auto out=[&](Check c) noexcept -> Reading {
        return {c,m,n,word<64>(b.stop),word<32>(b.header),word<88>(p),
                word<96>(p),word<100>(p),word<276>(h)};
    };
    // Reuse the original ABI, pin and integer helpers, NOT E2's result as a permit.
    if (k.lane!=Lane::file || !present(k.run) || !present(k.generation) ||
        !present(k.object) || !present(k.etl) || !present(k.session) ||
        !present(e.controller) || !present(e.observer) || e.controller==e.observer ||
        !bound(k,a.pins) || !bound(k,b.pins) ||
        e.controller!=a.reader || e.observer!=b.reader || !present(e.actual_path) ||
        first.actual_path!=e.actual_path || second.actual_path!=e.actual_path)
        return out(Check::binding);
    if (a.control!=1 || b.control!=1 || a.status!=0 || b.status!=0)
        return out(Check::control);
    if (!k.qpc_begin || k.qpc_end>INT64_MAX || k.qpc_begin>=k.qpc_end ||
        a.before_stop<k.qpc_begin || a.before_stop>=a.after_stop || a.after_stop>k.qpc_end ||
        a.before_stop!=b.before_stop || a.after_stop!=b.after_stop)
        return out(Check::window);
    if (p!=b.stop || h!=b.header) return out(Check::divergent);
    if (word<0>(p)<120 || !std::equal(k.session.begin(),k.session.end(),p.begin()+24) ||
        word<44>(h)!=8 || wide<56>(h) || wide<64>(h) || !wide<264>(h) ||
        wide<16>(h)<=wide<264>(h) || wide<16>(h)>INT64_MAX)
        return out(Check::layout);
    if (((m|n|e.requested_mode)&realtime)!=0 || word<100>(p)!=0)
        return out(Check::real_time);
    if (m!=n || e.requested_mode!=m) return out(Check::mode_mismatch);
    // Exact profile under test, NOT a claim Windows preserves both flags.
    if (m!=private_file) return out(Check::other_mode);
    if (!word<92>(p) || word<92>(p)!=word<36>(h) || word<88>(p)!=word<48>(h) ||
        word<96>(p)!=word<276>(h)) return out(Check::inconsistent);
    return out(word<96>(p)==0 ? Check::no_file_loss : Check::counter_consistent_only);
}
} // namespace df6::q03_file_e3

#ifdef DF6_FILE_E3_SELFTEST
#include <cstdio>
namespace {
using namespace df6::q03_file_e3;
template<std::size_t N> void set32(Bytes<N>& v,std::size_t i,u32 x) {
    for (unsigned j=0;j<4;++j) v.at(i+j)=static_cast<std::uint8_t>(x>>(8*j));
}
struct Fixture {
    Profile e{{Lane::file,{1},{2},{3},{4},{5},100,300},{6},{7},{8},private_file};
    View x{{e.pins,e.controller,1,0,125,155},e.actual_path},y{};
    Fixture() {
        auto& p=x.record.stop; auto& h=x.record.header;
        set32(p,0,1024); p[24]=5; set32(p,64,private_file);
        set32(p,88,1); set32(p,92,2); set32(p,96,3);
        set32(h,16,3000); set32(h,32,private_file); set32(h,36,2);
        set32(h,44,8); set32(h,48,1); set32(h,264,2000); set32(h,276,3);
        sync();
    }
    void sync() { y=x; y.record.reader=e.observer; }
};
}
int main() {
    int total=0,bad=0;
    auto test=[&](Fixture f,Check want) {
        ++total;
        const auto a=f.x.record,b=f.y.record;
        const auto v=inspect(f.e,f.x,f.y);
        if (v.check!=want || v.qualified || v.release ||
            v.stop_mode!=word<64>(a.stop) || v.header_mode!=word<32>(a.header) ||
            v.reread_stop_mode!=word<64>(b.stop) || v.reread_header_mode!=word<32>(b.header) ||
            v.events_lost!=word<88>(a.stop) || v.log_buffers_lost!=word<96>(a.stop) ||
            v.realtime_buffers_lost!=word<100>(a.stop) || v.header_total!=word<276>(a.header) ||
            a.stop!=f.x.record.stop || b.stop!=f.y.record.stop ||
            a.header!=f.x.record.header || b.header!=f.y.record.header) {
            ++bad; std::printf("failed:%d\n",total);
        }
    };
    Fixture f;
    test(f,Check::counter_consistent_only);
    ++total;
    if (reconcile(f.e.pins,f.e.controller,f.e.observer,f.x.record,f.y.record)!=Result::mode) ++bad;
    for (unsigned i=0;i<32;++i) {
        const u32 mode=private_file^(u32(1)<<i);
        const auto diff=(mode&realtime)?Check::real_time:Check::mode_mismatch;
        f=Fixture{}; set32(f.x.record.stop,64,mode); f.sync(); test(f,diff);
        f=Fixture{}; set32(f.x.record.header,32,mode); f.sync(); test(f,diff);
        f=Fixture{}; f.e.requested_mode=mode; test(f,diff);
        set32(f.x.record.stop,64,mode); set32(f.x.record.header,32,mode);
        f.sync(); test(f,(mode&realtime)?Check::real_time:Check::other_mode);
    }
    f=Fixture{}; f.e.requested_mode=1; set32(f.x.record.stop,64,1);
    set32(f.x.record.header,32,1); f.sync(); test(f,Check::other_mode);
    f=Fixture{}; set32(f.x.record.stop,96,0); set32(f.x.record.header,276,0);
    f.sync(); test(f,Check::no_file_loss); // EventsLost=1 is NOT LogBuffersLost.
    set32(f.x.record.header,276,1); f.sync(); test(f,Check::inconsistent);
    set32(f.x.record.stop,100,1); f.sync(); test(f,Check::real_time);
    f=Fixture{}; set32(f.x.record.stop,96,0x80000001u);
    set32(f.x.record.header,276,0x80000001u); f.sync(); test(f,Check::counter_consistent_only);
    f=Fixture{}; f.e.pins.lane=Lane::rt; test(f,Check::binding);
    f=Fixture{}; f.y.record.pins.generation={11}; test(f,Check::binding);
    f=Fixture{}; f.y.record.pins.object={11}; test(f,Check::binding);
    f=Fixture{}; f.y.record.pins.etl={11}; test(f,Check::binding);
    f=Fixture{}; f.y.actual_path={11}; test(f,Check::binding);
    f=Fixture{}; f.x.actual_path={11}; f.sync(); test(f,Check::binding);
    f=Fixture{}; f.x.actual_path={}; f.e.actual_path={}; f.sync(); test(f,Check::binding);
    f=Fixture{}; f.e.observer=f.e.controller; f.sync(); test(f,Check::binding);
    f=Fixture{}; f.y.record.reader=f.e.controller; test(f,Check::binding);
    f=Fixture{}; f.x.record.control=0; f.sync(); test(f,Check::control);
    f=Fixture{}; f.x.record.status=234; f.sync(); test(f,Check::control);
    f=Fixture{}; f.y.record.after_stop++; test(f,Check::window);
    f=Fixture{}; f.x.record.before_stop=99; f.sync(); test(f,Check::window);
    f=Fixture{}; f.y.record.stop[64]^=1; test(f,Check::divergent);
    f=Fixture{}; f.y.record.header[32]^=1; test(f,Check::divergent);
    f=Fixture{}; f.x.record.header[56]=1; f.sync(); test(f,Check::layout);
    f=Fixture{}; f.x.record.stop[24]=1; f.sync(); test(f,Check::layout);
    f=Fixture{}; f.x.record.header[48]=2; f.sync(); test(f,Check::inconsistent);
    f=Fixture{}; f.x.record.header[36]=1; f.sync(); test(f,Check::inconsistent);
    std::printf("Q03_FILE_E3 synthetic_total=%d failures=%d native=not_run qualified=false release=false\n",total,bad);
    return bad?1:0;
}
#endif
