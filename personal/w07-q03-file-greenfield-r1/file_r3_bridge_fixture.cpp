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
#include "file_r3_bridge.h"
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
EXPORT int df_r3_fixture(b::sink_v1 sink,b::handle parent,const b::u8* digest,b::u32 variant) {
    using namespace b;
    if(!sink || !digest || variant>6) return 20;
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
    if(!owner.confirm_closed()) return 23;
    return variant==6 ? 24 : 0;
}
