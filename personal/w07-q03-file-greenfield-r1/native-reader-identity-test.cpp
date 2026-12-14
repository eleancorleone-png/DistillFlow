#include "native-reader-identity.h"
#include <cstdio>
using namespace df::file_r1;
int main() {
  HANDLE token=nullptr;
  if(!OpenProcessToken(GetCurrentProcess(),TOKEN_QUERY,&token)) return 10;
  alignas(TOKEN_USER) BYTE buf[sizeof(TOKEN_USER)+SECURITY_MAX_SID_SIZE]{};
  DWORD got=0;
  const BOOL ok=GetTokenInformation(token,TokenUser,buf,sizeof(buf),&got);
  CloseHandle(token);
  if(!ok) return 11;
  TOKEN_USER u{};
  std::memcpy(&u,buf,sizeof(u));
  const SidBytes actual{u.User.Sid,GetLengthSid(u.User.Sid)};
  alignas(DWORD) BYTE alt[SECURITY_MAX_SID_SIZE]{};
  DWORD altSize=sizeof(alt);
  if(!CreateWellKnownSid(WinWorldSid,nullptr,alt,&altSize)||EqualSid(u.User.Sid,alt)) return 12;
  const SidBytes other{alt,altSize};
  if(verify_local_reader(actual,other)!=LocalReaderIdentity::match) return 1;
  if(verify_local_reader(other,actual)!=LocalReaderIdentity::wrong_reader) return 2;
  if(verify_local_reader(actual,actual)!=LocalReaderIdentity::roles_collide) return 3;
  if(verify_local_reader({actual.data,actual.size-1},other)!=LocalReaderIdentity::invalid_sid) return 4;
  if(verify_local_reader({},other)!=LocalReaderIdentity::invalid_sid) return 5;
  if(!verify_local_reader_lease(actual,other,actual)) return 6;
  if(verify_local_reader_lease(actual,other,other)) return 7;
  std::puts("7/7 native token identity cases passed; no enrollment or capture");
}
