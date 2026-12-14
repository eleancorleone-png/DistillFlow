// Research candidate: compare two pre-held fixture handles, not ETW admission.
// The owner must keep two distinct, trusted, non-inheritable handles open in
// this process for the check and its associated use. Caller must exclude concurrent
// close, reuse or flag change. This function never seeks, reads, or closes.
namespace q02 {
enum class Result { hold, metadata_only };
constexpr Result gate(bool distinct, bool same_object, bool anchor_pin, bool worker_pin) {
    return distinct && same_object && anchor_pin && worker_pin ? Result::metadata_only : Result::hold;
}
constexpr bool matrix() {
    for (unsigned i=0;i<16;i++)
        if ((gate(i&1,i&2,i&4,i&8)==Result::metadata_only)!=(i==15)) return false;
    return true;
}
static_assert(matrix(),"metadata gate");
}
#ifdef _WIN32
#include <windows.h>
#include <cstring>
#pragma comment(lib,"OneCore.lib")
#pragma comment(lib,"Kernel32.lib")
namespace q02 {
static bool pinned(HANDLE h, const FILE_ID_INFO& pin) noexcept {
    DWORD handleFlags{};
    if (!GetHandleInformation(h, &handleFlags) || (handleFlags & HANDLE_FLAG_INHERIT)) return false;
    FILE_ID_INFO id{};
    FILE_STANDARD_INFO s{};
    FILE_ATTRIBUTE_TAG_INFO a{};
    return GetFileType(h)==FILE_TYPE_DISK &&
        GetFileInformationByHandleEx(h,FileAttributeTagInfo,&a,sizeof a) &&
        !(a.FileAttributes & (FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT)) &&
        GetFileInformationByHandleEx(h,FileStandardInfo,&s,sizeof s) &&
        !s.Directory && !s.DeletePending && s.EndOfFile.QuadPart==4096 &&
        GetFileInformationByHandleEx(h,FileIdInfo,&id,sizeof id) &&
        id.VolumeSerialNumber==pin.VolumeSerialNumber &&
        std::memcmp(id.FileId.Identifier,pin.FileId.Identifier,16)==0;
}
Result fixture_pair(HANDLE anchor,HANDLE worker,const FILE_ID_INFO& pin) noexcept {
    if (!anchor || !worker || anchor==worker || anchor==INVALID_HANDLE_VALUE ||
        worker==INVALID_HANDLE_VALUE || !CompareObjectHandles(anchor,worker)) return Result::hold;
    return gate(true,true,pinned(anchor,pin),pinned(worker,pin));
}
}
#endif
