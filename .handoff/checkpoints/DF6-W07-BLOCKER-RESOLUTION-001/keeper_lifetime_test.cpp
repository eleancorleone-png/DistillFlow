// Test-only: exercises ownership with an ordinary, locally staged scratch
// input. No ETL, read of file data, protected storage, or true authority.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define _WIN32_WINNT 0x0A00
#include "q03_file_keeper_once_r1.h"
#include <cstdio>
#include <cstring>
#include <cwchar>

using namespace df_q03_file;
static bool deny(void* p, const request&, const read_lease&) noexcept {
    ++*static_cast<unsigned*>(p);
    return false;
}

int main() {
    HANDLE token{};
    TOKEN_ELEVATION e{};
    DWORD used{};
    if (!OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &token)) return 10;
    const bool query=GetTokenInformation(token, TokenElevation, &e, sizeof(e), &used)!=FALSE;
    CloseHandle(token);
    if (!query || used != sizeof(e) || e.TokenIsElevated) return 10;
    wchar_t base[MAX_PATH]{};
    const DWORD n=GetModuleFileNameW(nullptr,base,MAX_PATH);
    if (!n || n >= MAX_PATH) return 11;
    wchar_t* at=std::wcsrchr(base,L'\\');
    if (!at) return 11;
    const auto offset=static_cast<size_t>(at+1-base);
    constexpr wchar_t bin[]=L"q03_file_keeper_r1.dll";
    constexpr wchar_t file[]=L"keeper-plain-test.txt";
    if (offset+sizeof(bin)/sizeof(bin[0])>MAX_PATH ||
        offset+sizeof(file)/sizeof(file[0])>MAX_PATH) return 11;
    std::memcpy(base+offset,bin,sizeof(bin));
    HMODULE module=LoadLibraryExW(base,nullptr,LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!module) return 12;
    auto sym=GetProcAddress(module,"q03_file_keeper_observe_once_r1");
    decltype(&q03_file_keeper_observe_once_r1) call{};
    static_assert(sizeof(call)==sizeof(sym),"pointer size");
    std::memcpy(&call,&sym,sizeof(call));
    if (!call) { FreeLibrary(module); return 13; }
    std::memcpy(base+offset,file,sizeof(file));
    HANDLE h=CreateFileW(base,GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,
                         FILE_ATTRIBUTE_NORMAL,nullptr);
    if (h==INVALID_HANDLE_VALUE) { FreeLibrary(module); return 14; }
    const HANDLE prior=h;
    request r{};
    r.attempt[0]=1;
    r.session_generation[0]=1;
    r.expected_original.bytes=1;
    r.expected_original.digest[0]=1;
    if (!GetFileInformationByHandleEx(h,FileIdInfo,&r.expected_original.id,
                                      sizeof(r.expected_original.id))) {
        CloseHandle(h); FreeLibrary(module); return 15;
    }
    read_lease w{};
    w.lease_id[0]=1; w.attempt=r.attempt; w.session_generation=r.session_generation; w.original=h;
    unsigned witness=0;
    BYTE scratch[1]{42};
    const keeper_outcome out=call(&h,&r,&w,deny,&witness,scratch,sizeof(scratch));
    DWORD flags{};
    SetLastError(ERROR_SUCCESS);
    const bool invalidated=!GetHandleInformation(prior,&flags) &&
                            GetLastError()==ERROR_INVALID_HANDLE;
    const bool consumed=h==INVALID_HANDLE_VALUE;
    if (!consumed) CloseHandle(h);
    const bool unloaded=FreeLibrary(module)!=FALSE;
    std::printf("ADOPT=%d;ONE_WITNESS=%d;READ_DENIED=%d;CLOSE=%d;HANDLE_INVALID=%d;TRANSFER_EMPTY=%d;SCRATCH_UNTOUCHED=%d;UNLOAD=%d\n",
      out.ownership_transferred?1:0,witness==1?1:0,
      (out.observation==result::acquire_failed&&!out.read_possible)?1:0,
      (out.close_called&&out.closed)?1:0,invalidated?1:0,consumed?1:0,
      scratch[0]==42?1:0,unloaded?1:0);
    return out.ownership_transferred && witness==1 &&
        out.observation==result::acquire_failed && !out.read_possible &&
        out.close_called && out.closed && invalidated && consumed &&
        scratch[0]==42 && unloaded ? 0 : 16;
}
