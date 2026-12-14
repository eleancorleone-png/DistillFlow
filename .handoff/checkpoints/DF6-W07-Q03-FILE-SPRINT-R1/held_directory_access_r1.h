#ifndef DF_Q03_HELD_DIRECTORY_ACCESS_R1_H
#define DF_Q03_HELD_DIRECTORY_ACCESS_R1_H
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#ifndef _WIN32_WINNT
#define _WIN32_WINNT 0x0A00
#endif
#include <windows.h>
#include <aclapi.h>
#include <array>
#include <cstdint>
#include <cstring>

namespace df6::q03_directory {
enum class status { unknown, snapshot_only };
enum class decision { unknown, denied, allowed };
constexpr std::array<DWORD,7> candidate_rights{
    FILE_ADD_FILE, FILE_ADD_SUBDIRECTORY, FILE_DELETE_CHILD, DELETE,
    WRITE_DAC, WRITE_OWNER, READ_CONTROL};
struct snapshot {
    FILE_ID_INFO id{};
    std::array<decision,candidate_rights.size()> values{};
    DWORD win32=ERROR_INVALID_DATA;
};
inline bool same(const FILE_ID_INFO& a,const FILE_ID_INFO& b) noexcept {
    return a.VolumeSerialNumber==b.VolumeSerialNumber &&
      std::memcmp(&a.FileId,&b.FileId,sizeof(a.FileId))==0;
}
inline bool read_id(HANDLE h,FILE_ID_INFO& id) noexcept {
    FILE_ATTRIBUTE_TAG_INFO attrs{};
    const FILE_ID_128 zero{};
    return GetFileType(h)==FILE_TYPE_DISK &&
        GetFileInformationByHandleEx(h,FileAttributeTagInfo,&attrs,static_cast<DWORD>(sizeof(attrs))) &&
        (attrs.FileAttributes&FILE_ATTRIBUTE_DIRECTORY)!=0 &&
        (attrs.FileAttributes&FILE_ATTRIBUTE_REPARSE_POINT)==0 &&
        GetFileInformationByHandleEx(h,FileIdInfo,&id,static_cast<DWORD>(sizeof(id))) &&
        id.VolumeSerialNumber!=0 && std::memcmp(&id.FileId,&zero,sizeof(zero))!=0;
}
// Caller supplies an already held READ_CONTROL/metadata directory and an
// already authorized, stable impersonation token with TOKEN_QUERY. Does not
// open paths, impersonate, modify ACLs, grant access or establish enrollment.
[[nodiscard]] inline status inspect(HANDLE held,HANDLE role,
        const FILE_ID_INFO& expected,snapshot& out) noexcept {
    out={};
    FILE_ID_INFO id{};
    if(!read_id(held,id) || !same(id,expected) || !role) return status::unknown;
    PSECURITY_DESCRIPTOR descriptor=nullptr;
    const DWORD sd_status=GetSecurityInfo(held,SE_FILE_OBJECT,
        OWNER_SECURITY_INFORMATION|GROUP_SECURITY_INFORMATION|DACL_SECURITY_INFORMATION,
        nullptr,nullptr,nullptr,nullptr,&descriptor);
    struct release {
        PSECURITY_DESCRIPTOR sd;
        ~release(){ if(sd) LocalFree(sd); }
    } owned{descriptor};
    if(sd_status!=ERROR_SUCCESS || !descriptor || !IsValidSecurityDescriptor(descriptor)){
        out.win32=sd_status==ERROR_SUCCESS?ERROR_INVALID_SECURITY_DESCR:sd_status;
        return status::unknown;
    }
    // A NULL DACL is a configuration fault, not acceptable restrictive custody.
    BOOL present=FALSE, defaulted=FALSE;
    PACL dacl=nullptr;
    if(!GetSecurityDescriptorDacl(descriptor,&present,&dacl,&defaulted) || !present || !dacl){
       out.win32=ERROR_INVALID_ACL;
       return status::unknown;
    }
    snapshot result{};
    result.id=id;
    for(std::size_t i=0;i<candidate_rights.size();++i){
        GENERIC_MAPPING mapping{FILE_GENERIC_READ,FILE_GENERIC_WRITE,FILE_GENERIC_EXECUTE,FILE_ALL_ACCESS};
        alignas(PRIVILEGE_SET) std::array<BYTE,512> privilege{};
        DWORD length=static_cast<DWORD>(privilege.size()), granted=0;
        BOOL allowed=FALSE;
        if(!AccessCheck(descriptor,role,candidate_rights[i],&mapping,
                        reinterpret_cast<PPRIVILEGE_SET>(privilege.data()),&length,&granted,&allowed)){
            out.win32=GetLastError();
            return status::unknown;
        }
        if(allowed && (granted&candidate_rights[i])!=candidate_rights[i]) return status::unknown;
        result.values[i]=allowed?decision::allowed:decision::denied;
    }
    FILE_ID_INFO again{};
    if(!read_id(held,again) || !same(id,again)) return status::unknown;
    result.win32=ERROR_SUCCESS;
    out=result;
    return status::snapshot_only;
}
}
#endif
