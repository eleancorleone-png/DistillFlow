#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define _WIN32_WINNT 0x0A00
#include "file_archive_internal_r1.h"

extern "C" df_w07_file_archive::result df_file_archive_readback_r1(
    HANDLE reader,const df_w07_file_archive::pin* expected,BYTE* out,DWORD capacity) noexcept {
    using namespace df_w07_file_archive;
    if (!expected || !out) return result::refused;
    const pin p=*expected;
    if (!pin_valid(p) || p.byte_count > capacity) return result::refused;
    SecureZeroMemory(out,p.byte_count);
    if (!same_object(reader,p,p.byte_count) || !at(reader,0)) return result::refused;
    BYTE tail{};
    DWORD got{},extra=1u;
    if (!ReadFile(reader,out,p.byte_count,&got,nullptr) || got!=p.byte_count ||
        !ReadFile(reader,&tail,1u,&extra,nullptr) || extra!=0 ||
        !hash_matches(out,p) || !same_object(reader,p,p.byte_count) ||
        !at(reader,p.byte_count)) {
        SecureZeroMemory(out,p.byte_count);
        return result::readback_mismatch;
    }
    return result::readback_matches;
}
