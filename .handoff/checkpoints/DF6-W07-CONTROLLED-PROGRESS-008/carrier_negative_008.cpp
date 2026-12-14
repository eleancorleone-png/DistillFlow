// Failure injection only. No ETW, disk handle, or real authorization.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define _WIN32_WINNT 0x0A00
#include "q03_file_carrier_008.h"
#include <cstdio>
#include <cstring>
#include <cwchar>
using namespace df_q03_file;

struct harness {
    int acq{}, conf{}, rel{};
    bool grant{}, release_ok{true};
    HANDLE event{};
};
static bool acquire(void* c, const request& r, read_lease& v) noexcept {
    auto& h = *static_cast<harness*>(c);
    ++h.acq;
    if (!h.grant) return false;
    v.lease_id[0] = 1;
    v.attempt = r.attempt;
    v.session_generation = r.session_generation;
    v.original = h.event;
    v.original_pin = r.expected_original;
    v.observer_sid_bytes = sizeof(v.observer_sid);
    return CreateWellKnownSid(WinWorldSid,nullptr,v.observer_sid,&v.observer_sid_bytes) != FALSE;
}
static bool confirm(void* c, const request&, const read_lease&) noexcept {
    ++static_cast<harness*>(c)->conf;
    return false; // Test port can never permit an observer read.
}
static bool release(void* c, const read_lease&) noexcept {
    auto& h = *static_cast<harness*>(c);
    ++h.rel;
    return h.release_ok;
}

int main() {
    HANDLE token{};
    TOKEN_ELEVATION e{};
    DWORD used{};
    if (!OpenProcessToken(GetCurrentProcess(),TOKEN_QUERY,&token)) return 10;
    const bool query = GetTokenInformation(token,TokenElevation,&e,sizeof(e),&used) != FALSE;
    CloseHandle(token);
    if (!query || used != sizeof(e) || e.TokenIsElevated) return 10;
    wchar_t f[MAX_PATH]{};
    DWORD n = GetModuleFileNameW(nullptr, f, MAX_PATH);
    if (!n || n >= MAX_PATH) return 11;
    wchar_t* slash = std::wcsrchr(f,L'\\');
    constexpr wchar_t lib[]=L"q03_file_component_008.dll";
    if (!slash || (slash+1-f)+sizeof(lib)/sizeof(lib[0])>MAX_PATH) return 11;
    std::memcpy(slash+1, lib, sizeof(lib));
    HMODULE module = LoadLibraryExW(f,nullptr,LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!module) return 12;
    auto sym=GetProcAddress(module,"q03_file_carrier_observe_008");
    decltype(&q03_file_carrier_observe_008) call{};
    static_assert(sizeof(call)==sizeof(sym),"pointer widths");
    std::memcpy(&call,&sym,sizeof(call));
    if (!call) { FreeLibrary(module); return 13; }
    harness h{};
    const custody_port p{&h,acquire,confirm,release};
    request r{};
    BYTE scratch[1]{42};
    const bool invalid = call(&p,&r,scratch,1)==result::invalid_input &&
                         h.acq==0 && h.conf==0 && h.rel==0;
    r.attempt[0]=1;
    r.session_generation[0]=1;
    r.expected_original.bytes=1;
    r.expected_original.id.VolumeSerialNumber=1;
    r.expected_original.id.FileId.Identifier[0]=1;
    r.expected_original.digest[0]=1;
    const bool fail_acquire = call(&p,&r,scratch,1)==result::acquire_failed &&
                              h.acq==1 && h.conf==0 && h.rel==0;
    h.grant=true;
    const bool invalid_lease = call(&p,&r,scratch,1)==result::inconsistent_lease &&
                               h.acq==2 && h.conf==0 && h.rel==1;
    h.event=CreateEventW(nullptr,FALSE,FALSE,nullptr);
    const bool refuse_before = h.event &&
        call(&p,&r,scratch,1)==result::confirm_before_failed &&
        h.acq==3 && h.conf==1 && h.rel==2;
    h.release_ok=false;
    const bool fail_release = h.event &&
        call(&p,&r,scratch,1)==result::release_failed &&
        h.acq==4 && h.conf==2 && h.rel==3;
    if (h.event) CloseHandle(h.event);
    const bool unloaded=FreeLibrary(module)!=FALSE;
    const bool unchanged=scratch[0]==42;
    std::printf("INVALID=%d;ACQUIRE_FAIL=%d;INVALID_LEASE_RELEASED=%d;BEFORE_REFUSED=%d;RELEASE_FAIL=%d;SCRATCH_UNTOUCHED=%d;UNLOAD=%d;NO_ETW=1\n",
      invalid?1:0,fail_acquire?1:0,invalid_lease?1:0,refuse_before?1:0,
      fail_release?1:0,unchanged?1:0,unloaded?1:0);
    return invalid && fail_acquire && invalid_lease && refuse_before &&
           fail_release && unchanged && unloaded ? 0 : 14;
}
