// Isolated ABI smoke test only. Never opens a database or performs authorization.
#ifndef _WIN32_WINNT
#define _WIN32_WINNT 0x0A00
#endif
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <cstdio>
#include <cstring>
#include <cwchar>
#include "claim_sql.h"

static bool nonprivileged_current_process() noexcept {
  HANDLE token{};
  if (OpenThreadToken(GetCurrentThread(), TOKEN_QUERY, TRUE, &token)) {
    CloseHandle(token);
    return false;
  }
  if (GetLastError() != ERROR_NO_TOKEN ||
      !OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &token)) return false;
  TOKEN_ELEVATION e{};
  DWORD n{};
  const bool query = GetTokenInformation(token, TokenElevation, &e, sizeof(e), &n) != FALSE;
  CloseHandle(token);
  if (!query || n != sizeof(e) || e.TokenIsElevated) return false;
  alignas(void*) BYTE sid[SECURITY_MAX_SID_SIZE]{};
  DWORD len=sizeof(sid);
  BOOL member=TRUE;
  return CreateWellKnownSid(WinBuiltinAdministratorsSid,nullptr,sid,&len) &&
         CheckTokenMembership(nullptr,sid,&member) && !member;
}

int main() {
  static_assert(sizeof(void*) == 8, "AMD64 pointer size required");
  if (!nonprivileged_current_process()) {
    std::puts("HOLD_NONPRIVILEGED_TOKEN_REQUIRED;DLL_NOT_LOADED");
    return 10;
  }
  wchar_t full[MAX_PATH]{};
  DWORD n=GetModuleFileNameW(nullptr,full,MAX_PATH);
  if (!n || n>=MAX_PATH) return 11;
  wchar_t* slash=std::wcsrchr(full,L'\\');
  if (!slash) return 11;
  constexpr wchar_t name[]=L"q01_g3b_sqlite_006.dll";
  size_t off=static_cast<size_t>(slash+1-full);
  if (off+sizeof(name)/sizeof(name[0])>MAX_PATH) return 11;
  std::memcpy(full+off,name,sizeof(name));
  HMODULE m=LoadLibraryExW(full,nullptr,LOAD_LIBRARY_SEARCH_SYSTEM32);
  if (!m) { std::printf("LOAD_FAILED_WIN32=%lu\n",GetLastError()); return 12; }
  wchar_t loaded[MAX_PATH]{};
  n=GetModuleFileNameW(m,loaded,MAX_PATH);
  bool exact=n>0 && n<MAX_PATH && std::wcscmp(loaded,full)==0;
  const char* names[]={"q01_claim_change","q01_claim_change_bound","q01_sql_close_retained",
                        "q01g2_insert_original","q01g2_read_reserved"};
  unsigned seen=0;
  if (exact) for (auto s:names) if (GetProcAddress(m,s)) ++seen;
  int null_rc=-1, empty_rc=-1;
  sqlite3* slot=nullptr;
  if (exact && seen==5) {
    auto p=GetProcAddress(m,"q01_sql_close_retained");
    decltype(&q01_sql_close_retained) call{};
    static_assert(sizeof(call)==sizeof(p),"function pointer widths");
    std::memcpy(&call,&p,sizeof(call));
    if (call) { null_rc=call(nullptr); empty_rc=call(&slot); }
  }
  bool unloaded=FreeLibrary(m)!=FALSE;
  std::printf("TOKEN_NOT_ELEVATED=1;PATH_MATCH=%d;EXPORTS=%u;NULL_SLOT=%d;EMPTY_SLOT=%d;SLOT_NULL=%d;UNLOAD=%d;DB_NOT_OPENED=1\n",
              exact?1:0,seen,null_rc,empty_rc,slot==nullptr?1:0,unloaded?1:0);
  return exact && seen==5 && null_rc==0 && empty_rc==1 && slot==nullptr && unloaded ? 0 : 13;
}
