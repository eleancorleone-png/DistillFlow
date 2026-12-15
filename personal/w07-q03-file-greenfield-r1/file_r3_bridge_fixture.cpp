// Test-only ordinary object, no tracing, credentials, original path or writer.
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define _WIN32_WINNT 0x0A00
#define EXPORT extern "C" __declspec(dllexport)
#else
#include <sys/stat.h>
#include <unistd.h>
#define EXPORT extern "C"
#endif
#include "file_positive_r15.h"
namespace positive = df::file_positive;
namespace seq = df6::q03_file_e2_controller;
namespace b = df::file_bridge;

namespace {
using namespace b;
bool sample(handle h,identity& id,u64& count) {
#ifdef _WIN32
    FILE_ID_INFO actual{};
    LARGE_INTEGER size{};
    auto native=reinterpret_cast<HANDLE>(h);
    if(!GetFileInformationByHandleEx(native,FileIdInfo,&actual,sizeof(actual)) ||
       !GetFileSizeEx(native,&size) || size.QuadPart<=0) return false;
    id=object(actual);
    count=static_cast<u64>(size.QuadPart);
#else
    struct stat row{};
    if(fstat(static_cast<int>(h),&row) || row.st_size<=0) return false;
    id.volume=row.st_dev;
    for(unsigned i=0;i<8;++i) id.id[15-i]=static_cast<u8>(row.st_ino>>(8*i));
    count=static_cast<u64>(row.st_size);
#endif
    return true;
}
}

// The parent supplies its own disposable file and an expected test digest.
// The fixture owns a different metadata handle and never closes the parent's.
static int ordinary(b::sink_v1 sink,b::handle parent,const b::u8* digest,b::u32 variant,
                    b::u32 lost,positive::reply* reply) {
    using namespace b;
    if(!sink || !digest || variant>(reply ? 12U : 6U)) return 20;
#ifdef _WIN32
    auto native=ReOpenFile(reinterpret_cast<HANDLE>(parent),FILE_READ_ATTRIBUTES,
                           FILE_SHARE_READ|FILE_SHARE_WRITE,FILE_FLAG_OPEN_REPARSE_POINT);
    if(native==INVALID_HANDLE_VALUE) return 21;
    const handle h=reinterpret_cast<handle>(native);
#else
    const int native=dup(static_cast<int>(parent));
    if(native<0) return 21;
    const handle h=static_cast<handle>(native);
#endif
    handoff owner(sink);
    std::array<u8,120> q{};
    q[0]=120; q[64]=1;
    std::fill_n(q.begin()+24,16,static_cast<u8>('s'));
    auto stop=q;
    stop[92]=2;
    std::array<u8,280> header{};
    header[16]=20; header[264]=10;
    header[32]=1; header[36]=2; header[44]=8;
    std::fill_n(header.begin()+56,16,static_cast<u8>(0x7e)); // must be scrubbed
    if(reply) {
        le(stop.data()+96,lost); le(header.data()+276,lost);
        if(variant==7) header[276]^=1;
        if(variant==8) { stop[88]=1; header[48]=1; }
        if(variant==9) q[96]=1;
        if(variant==10) header[264]=0;
        if(variant==11) { q[66]=0x40; stop[66]=0x40; }
    }
    identity first{},last{};
    u64 count{};
    bool ok=sample(h,first,count) && owner.before(h,first,0,11,30,q.data());
    if(ok) ok=sample(h,last,count);
    if(variant==1) last.id[15]^=1;
    if(variant==2) stop[100]=1;
    if(variant==3) stop[24]^=1;
    if(ok) ok=owner.after(h,last,variant==4 ? 1U : 0U,30,40,stop.data(),header.data(),count,digest);
#ifdef _WIN32
    const bool released=CloseHandle(native)!=0;
#else
    const bool released=close(native)==0;
#endif
    if(!ok || !released || variant==5) return 22;
    if(reply) {
        seq::scope scope{};
        scope.attempt[0]=1; scope.generation[0]=2;
        scope.session.fill(static_cast<b::u8>('s'));
        scope.begin=11; scope.end=40;
        seq::sequential_join_once join(scope);
        seq::notes n{};
        if(!join.take_query_result(scope,0,0,11,30,q) ||
           join.take_stop_result(scope,1,0,30,40,stop,header,n)!=seq::outcome::observed_only_not_sealed)
            return 25;
        if(variant==12) n.snapshots.stop[108]^=1; // post-retention drift
        const int result=positive::publish(owner,n,*reply);
        return variant==6 ? 22 : result; // diagnostic veto even with intact bytes
    }
    if(!owner.confirm_closed()) return 23;
    return variant==6 ? 24 : 0;
}

EXPORT int df_r3_fixture(b::sink_v1 sink,b::handle parent,const b::u8* digest,b::u32 variant) {
    return ordinary(sink,parent,digest,variant,0,nullptr);
}
EXPORT int df_positive_fixture(b::sink_v1 sink,b::handle parent,const b::u8* digest,
                               b::u32 variant,b::u32 lost,b::u8* out) {
    if(!out) return 29;
    positive::reply r{};
    const auto result=ordinary(sink,parent,digest,variant,lost,&r);
    std::memcpy(out,r.data(),r.size());
    return result;
}
