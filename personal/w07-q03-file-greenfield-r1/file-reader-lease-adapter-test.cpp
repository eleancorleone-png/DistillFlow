#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define _WIN32_WINNT 0x0A00
#include "file-reader-lease-adapter.h"
#include <cstdio>
using namespace df_q03_file;
using namespace df::file_r1;
struct Up { read_lease l{}; unsigned calls{}; authority_verdict_r1 verdict=authority_verdict_r1::admitted_with_effect_order; };
int main(){
    HANDLE token=nullptr;
    if(!OpenProcessToken(GetCurrentProcess(),TOKEN_QUERY,&token)) return 10;
    alignas(TOKEN_USER) BYTE buf[sizeof(TOKEN_USER)+SECURITY_MAX_SID_SIZE]{};
    DWORD got{};
    const BOOL ok=GetTokenInformation(token,TokenUser,buf,sizeof(buf),&got);
    CloseHandle(token);
    if(!ok) return 11;
    TOKEN_USER tu{};
    std::memcpy(&tu,buf,sizeof(tu));
    const SidBytes own{tu.User.Sid,GetLengthSid(tu.User.Sid)};
    alignas(DWORD) BYTE otherbuf[SECURITY_MAX_SID_SIZE]{};
    DWORD n=sizeof(otherbuf);
    if(!CreateWellKnownSid(WinWorldSid,nullptr,otherbuf,&n)) return 12;
    const SidBytes other{otherbuf,n};
    Up u{};
    auto stop=+[](void* p,const ctrl::scope&,const ctrl::notes&,const request&) noexcept {++static_cast<Up*>(p)->calls;return true;};
    auto bind=+[](void* p,HANDLE,const request&,read_lease& out) noexcept {auto& s=*static_cast<Up*>(p);++s.calls;out=s.l;return true;};
    auto current=+[](void* p,authority_phase_r1,const request&,const read_lease&) noexcept {auto& s=*static_cast<Up*>(p);++s.calls;return s.verdict;};
    completion_ports_r1 ports{stop,bind,current,&u};
    IdentityBoundFilePorts wrong(ports,other,own), good(ports,own,other), shared(ports,own,own);
    auto w=wrong.callbacks(),g=good.callbacks();
    using V=authority_verdict_r1;
    using P=authority_phase_r1;
    const HANDLE tag=reinterpret_cast<HANDLE>(static_cast<ULONG_PTR>(0x100));
    request r{};read_lease l{};
    if(w.verify_stop(w.context,{}, {},r) || u.calls || shared.callbacks().current) return 1;
    if(!g.verify_stop(g.context,{}, {},r) || u.calls!=1) return 2;
    u.l.original=tag; u.l.observer_sid_bytes=static_cast<DWORD>(sizeof(u.l.observer_sid)+1);
    if(g.bind_fresh_reader_lease(g.context,tag,r,l)) return 3;
    u.l.observer_sid_bytes=n; std::memcpy(u.l.observer_sid,otherbuf,n);
    if(g.bind_fresh_reader_lease(g.context,tag,r,l)) return 4;
    u.l.observer_sid_bytes=static_cast<DWORD>(own.size);
    std::memcpy(u.l.observer_sid,own.data,own.size);
    const auto before_invalid=u.calls;
    const auto original_before=l.original;
    if(g.bind_fresh_reader_lease(g.context,nullptr,r,l) ||
       g.bind_fresh_reader_lease(g.context,INVALID_HANDLE_VALUE,r,l) ||
       u.calls!=before_invalid || l.original!=original_before) return 5;
    if(!g.bind_fresh_reader_lease(g.context,tag,r,l) || u.calls!=before_invalid+1) return 13;
    r.attempt[0]=1; r.session_generation[0]=2;
    r.expected_original.id.VolumeSerialNumber=7; r.expected_original.id.FileId.Identifier[0]=8;
    r.expected_original.bytes=9; r.expected_original.digest[0]=3;
    l.attempt=r.attempt; l.session_generation=r.session_generation; l.lease_id[0]=10; l.original_pin=r.expected_original;
    phase_authority_binding_r1 all(r,l,g.current,g.context);
    if(!all.invoke(&all,r,l)||!all.invoke(&all,r,l)||!all.invoke(&all,r,l)||!all.three_verified_phases())return 6;
    if(all.invoke(&all,r,l)||all.three_verified_phases()) return 7;
    phase_authority_binding_r1 before(r,l,g.current,g.context);
    if(!before.invoke(&before,r,l))return 8;
    u.verdict=V::observation_only;
    if(before.invoke(&before,r,l)||before.three_verified_phases())return 9;
    u.verdict=V::admitted_with_effect_order;
    phase_authority_binding_r1 after(r,l,g.current,g.context);
    if(!after.invoke(&after,r,l)||!after.invoke(&after,r,l))return 10;
    u.verdict=V::denied;
    if(after.invoke(&after,r,l)||after.three_verified_phases()||g.current(g.context,P::after_read,r,l)!=V::denied)return 11;
    std::puts("11 callback assertions passed; no file IO, no registration, no ETW");
}
