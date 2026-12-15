#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include "file_observer_b_r22.h"
#include <cstdio>
#include <cstring>

using namespace df::file_b_r22;
struct Local {
    HANDLE h=INVALID_HANDLE_VALUE;
    explicit Local(HANDLE v) noexcept : h(v){}
    ~Local(){if(h&&h!=INVALID_HANDLE_VALUE) CloseHandle(h);}
    bool exact() const noexcept{return h&&h!=INVALID_HANDLE_VALUE;}
};
struct Temp {wchar_t name[MAX_PATH]{};~Temp(){if(name[0]) DeleteFileW(name);}};
struct Calls{unsigned count{};unsigned deny_at{};bool ordered=true;};
static Current current(void* p,Phase phase,const Pin&) noexcept {
    auto& s=*static_cast<Calls*>(p);
    if(static_cast<unsigned>(phase)!=s.count)s.ordered=false;
    ++s.count;
    return s.deny_at==s.count?Current::observation_only:Current::current_with_effect_order;
}
int main() {
    wchar_t dir[MAX_PATH]{};
    Temp f{};
    const DWORD dn=GetTempPathW(MAX_PATH,dir);
    if(!dn||dn>=MAX_PATH||!GetTempFileNameW(dir,L"ob2",0,f.name))return 2;
    {
        Local h(CreateFileW(f.name,GENERIC_WRITE,0,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr));
        DWORD n{};
        if(!h.exact()||!WriteFile(h.h,"abc",3,&n,nullptr)||n!=3)return 3;
    }
    Local broad(CreateFileW(f.name,GENERIC_READ|GENERIC_WRITE,7,nullptr,OPEN_EXISTING,
                            FILE_FLAG_OPEN_REPARSE_POINT,nullptr));
    Local h(CreateFileW(f.name,GENERIC_READ,7,nullptr,OPEN_EXISTING,FILE_FLAG_OPEN_REPARSE_POINT,nullptr));
    FILE_ID_INFO id{};
    if(!broad.exact()||!h.exact()||!GetFileInformationByHandleEx(h.h,FileIdInfo,&id,sizeof id))return 4;
    Pin p{};
    p.volume=id.VolumeSerialNumber;p.bytes=3;p.attempt[0]=1;p.generation[0]=2;p.lease[0]=3;
    std::memcpy(p.file.data(),id.FileId.Identifier,p.file.size());
    p.digest={0xba,0x78,0x16,0xbf,0x8f,0x01,0xcf,0xea,0x41,0x41,0x40,0xde,0x5d,0xae,0x22,0x23,
              0xb0,0x03,0x61,0xa3,0x96,0x17,0x7a,0x9c,0xb4,0x10,0xff,0x61,0xf2,0x00,0x15,0xad};
    Calls zero{}; Observer denied(p);
    if(denied.observe(broad.h,p,current,&zero).state!=State::held||zero.count)return 5;
    Observer mismatch(p);auto bad=p;bad.lease[0]^=1;
    if(mismatch.observe(h.h,bad,current,&zero).state!=State::held||zero.count)return 6;
    Observer absent(p);
    if(absent.observe(h.h,p,nullptr,nullptr).state!=State::held)return 7;
    Calls stop{};stop.deny_at=2; Observer pre(p);
    if(pre.observe(h.h,p,current,&stop).state!=State::held||stop.count!=2)return 8;
    LARGE_INTEGER none{},old{};
    if(!SetFilePointerEx(h.h,none,&old,FILE_CURRENT)||old.QuadPart!=0)return 9;
    Calls ok{}; Observer matched(p);
    const auto r=matched.observe(h.h,p,current,&ok);
    if(r.state!=State::observed_only||r.bytes!=3||r.digest!=p.digest||!ok.ordered||ok.count!=3)return 10;
    if(matched.observe(h.h,p,current,&ok).state!=State::held||ok.count!=3)return 11;
    if(!SetFilePointerEx(h.h,none,nullptr,FILE_BEGIN)) return 12;
    Calls close{};close.deny_at=3; Observer after(p);
    if(after.observe(h.h,p,current,&close).state!=State::held||close.count!=3)return 13;
    std::puts("{\"runtime\":\"WINDOWS\",\"fixture\":\"ORDINARY_SYNTHETIC\",\"status\":\"PASS\",\"cases\":[\"writable_handle_refused\",\"wrong_pin_no_port\",\"missing_port_denied\",\"pre_veto_no_read\",\"native_sha_then_eof\",\"single_instance_no_retry\",\"post_veto_no_evidence\"],\"actual_roles\":false,\"accepted\":false}");
}
