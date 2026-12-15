#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include "file_observer_b_r22.h"
#include <bcrypt.h>
#include <algorithm>
#include <cstring>

namespace df::DF_FILE_B_NS {
namespace {
template<class T> bool nonzero(const T& a) noexcept {
    return std::any_of(a.begin(),a.end(),[](unsigned char v){return v!=0;});
}
struct BasicObject {
    ULONG attributes, access, handles, pointers, reserved[10];
};
bool readonly_granted(HANDLE h) noexcept {
    if(!h || h==INVALID_HANDLE_VALUE) return false;
    HMODULE mod=GetModuleHandleW(L"ntdll.dll");
    if(!mod) return false;
    using Query=LONG (NTAPI*)(HANDLE,ULONG,PVOID,ULONG,PULONG);
    FARPROC addr=GetProcAddress(mod,"NtQueryObject");
    if(!addr) return false;
    Query query{};
    static_assert(sizeof(query)==sizeof(addr));
    std::memcpy(&query,&addr,sizeof query);
    DWORD flags{};
    BasicObject data{};
    ULONG size{};
    return query(h,0,&data,sizeof data,&size)==0 && size==sizeof data &&
        GetHandleInformation(h,&flags) && !(flags & HANDLE_FLAG_INHERIT) &&
        (data.access & ~0x00120089u)==0 && (data.access & 0x81u)==0x81u;
}
bool pinned_file(HANDLE h,const Pin& p) noexcept {
    FILE_ATTRIBUTE_TAG_INFO attr{};
    FILE_ID_INFO id{};
    LARGE_INTEGER size{};
    return GetFileType(h)==FILE_TYPE_DISK &&
        GetFileInformationByHandleEx(h,FileAttributeTagInfo,&attr,sizeof attr) &&
        !(attr.FileAttributes & (FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT)) &&
        GetFileInformationByHandleEx(h,FileIdInfo,&id,sizeof id) &&
        id.VolumeSerialNumber==p.volume &&
        std::memcmp(id.FileId.Identifier,p.file.data(),p.file.size())==0 &&
        GetFileSizeEx(h,&size) && size.QuadPart>=0 &&
        static_cast<std::uint64_t>(size.QuadPart)==p.bytes;
}
bool current_cursor(HANDLE h,std::uint64_t expected) noexcept {
    LARGE_INTEGER zero{},offset{};
    return SetFilePointerEx(h,zero,&offset,FILE_CURRENT) && offset.QuadPart>=0 &&
           static_cast<std::uint64_t>(offset.QuadPart)==expected;
}
struct Digest {
    BCRYPT_ALG_HANDLE alg{};
    BCRYPT_HASH_HANDLE hash{};
    std::array<UCHAR,4096> object{};
    bool start() noexcept {
        DWORD object_len{}, written{};
        return BCryptOpenAlgorithmProvider(&alg,BCRYPT_SHA256_ALGORITHM,nullptr,0)==0 &&
            BCryptGetProperty(alg,BCRYPT_OBJECT_LENGTH,reinterpret_cast<PUCHAR>(&object_len),
                             sizeof object_len,&written,0)==0 && written==sizeof object_len &&
            object_len>0 && object_len<=object.size() &&
            BCryptCreateHash(alg,&hash,object.data(),object_len,nullptr,0,0)==0;
    }
    bool close() noexcept {
        bool ok=true;
        if(hash) {ok=(BCryptDestroyHash(hash)==0);hash=nullptr;}
        if(alg) {ok=(BCryptCloseAlgorithmProvider(alg,0)==0)&&ok;alg=nullptr;}
        SecureZeroMemory(object.data(),object.size());
        return ok;
    }
    ~Digest() {close();}
};
struct Scratch {
    std::array<UCHAR,4096> bytes{};
    ~Scratch(){SecureZeroMemory(bytes.data(),bytes.size());}
};
}
Result Observer::observe(HANDLE h,const Pin& port_pin,Verify verify,void* opaque) noexcept {
    if(spent_.test_and_set(std::memory_order_acq_rel)) return {};
    if(!verify || port_pin!=expected_ || !expected_.volume || !expected_.bytes ||
       !nonzero(expected_.file)||!nonzero(expected_.attempt)||!nonzero(expected_.generation)||
       !nonzero(expected_.lease)||!nonzero(expected_.digest)||!readonly_granted(h)||
       !pinned_file(h,expected_)||!current_cursor(h,0)) return {};
    const auto permit=[&](Phase ph) noexcept {
        return verify(opaque,ph,expected_)==Current::current_with_effect_order;
    };
    if(!permit(Phase::borrow)||!permit(Phase::before_read)||
       !readonly_granted(h)||!pinned_file(h,expected_)||!current_cursor(h,0)) return {};
    Digest dig{};
    if(!dig.start()) return {};
    Scratch scratch{};
    DWORD got{};
    auto left=expected_.bytes;
    while(left) {
        const auto n=static_cast<DWORD>(std::min<std::uint64_t>(left,scratch.bytes.size()));
        if(!ReadFile(h,scratch.bytes.data(),n,&got,nullptr)||!got||got>n||
           BCryptHashData(dig.hash,scratch.bytes.data(),got,0)!=0) return {};
        left-=got;
    }
    if(!ReadFile(h,scratch.bytes.data(),1,&got,nullptr)||got||
       !current_cursor(h,expected_.bytes)||!pinned_file(h,expected_)||!readonly_granted(h)) return {};
    Hash found{};
    if(BCryptFinishHash(dig.hash,found.data(),static_cast<ULONG>(found.size()),0)!=0 ||
       !dig.close() || found!=expected_.digest || !permit(Phase::after_read) ||
       !pinned_file(h,expected_) || !current_cursor(h,expected_.bytes) || !readonly_granted(h)) return {};
    return {State::observed_only,expected_.bytes,found};
}
}
