#ifndef DF_W07_FILE_ARCHIVE_INTERNAL_R1_H
#define DF_W07_FILE_ARCHIVE_INTERNAL_R1_H
#include "file_archive_handle_r1.h"
#include <bcrypt.h>
#include <cstring>

namespace df_w07_file_archive {
inline bool pin_valid(const pin& p) noexcept {
    const FILE_ID_128 zero{};
    const digest blank{};
    return p.byte_count > 0u && p.byte_count <= 4u * 1024u * 1024u &&
        p.object.VolumeSerialNumber != 0 &&
        std::memcmp(&p.object.FileId, &zero, sizeof(zero)) != 0 && p.sha256 != blank;
}
inline bool same_object(HANDLE h, const pin& p, LONGLONG size) noexcept {
    DWORD flags{};
    FILE_ID_INFO id{};
    FILE_STANDARD_INFO standard{};
    FILE_ATTRIBUTE_TAG_INFO attr{};
    return h && h != INVALID_HANDLE_VALUE && GetFileType(h) == FILE_TYPE_DISK &&
        GetHandleInformation(h,&flags) && !(flags & HANDLE_FLAG_INHERIT) &&
        GetFileInformationByHandleEx(h,FileIdInfo,&id,sizeof(id)) &&
        id.VolumeSerialNumber == p.object.VolumeSerialNumber &&
        std::memcmp(&id.FileId,&p.object.FileId,sizeof(id.FileId)) == 0 &&
        GetFileInformationByHandleEx(h,FileStandardInfo,&standard,sizeof(standard)) &&
        !standard.Directory && !standard.DeletePending && standard.NumberOfLinks == 1 &&
        standard.EndOfFile.QuadPart == size &&
        GetFileInformationByHandleEx(h,FileAttributeTagInfo,&attr,sizeof(attr)) &&
        !attr.ReparseTag && !(attr.FileAttributes & (FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT));
}
inline bool at(HANDLE h,LONGLONG n) noexcept {
    const LARGE_INTEGER zero{};
    LARGE_INTEGER position{};
    return SetFilePointerEx(h,zero,&position,FILE_CURRENT) && position.QuadPart==n;
}
inline bool hash_matches(const BYTE* bytes, const pin& p) noexcept {
    digest hash{};
    return BCryptHash(BCRYPT_SHA256_ALG_HANDLE,nullptr,0,
                      const_cast<BYTE*>(bytes),p.byte_count,
                      hash.data(),static_cast<ULONG>(hash.size()))==0 && hash==p.sha256;
}
}
#endif
