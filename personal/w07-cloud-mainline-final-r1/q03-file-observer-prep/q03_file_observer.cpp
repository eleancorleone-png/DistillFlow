// Q03 FILE: no ETW, no service, no token/ACL changes, no original machine.
// From archived Q03 FILE R2 identify/describe: FileIdInfo + exact ReadFile
// + TRUE/zero EOF + BCrypt SHA256 on the same Windows disk handle.
// https://learn.microsoft.com/windows/win32/api/winbase/ns-winbase-file_id_info
// https://learn.microsoft.com/windows/win32/fileio/testing-for-the-end-of-a-file
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define _WIN32_WINNT 0x0A00
#include <windows.h>
#include <bcrypt.h>
#include <cstdio>
#include <cstring>
#include <array>
#include <cwchar>
#include <cstddef>
#include <cerrno>
#include <string>
#include <iterator>
#include <cstdlib>

namespace q03file {
constexpr DWORD max_bytes=2097152;
struct handle {
  HANDLE h=INVALID_HANDLE_VALUE;
  ~handle(){if(h && h!=INVALID_HANDLE_VALUE)CloseHandle(h);}
  explicit operator bool() const {return h && h!=INVALID_HANDLE_VALUE;}
};
struct pin {
  FILE_ID_INFO id{};
  LONGLONG bytes{};
  std::array<BYTE,32> digest{};
};
bool identify(HANDLE h, FILE_ID_INFO& id, LONGLONG& n) {
  LARGE_INTEGER sz{};
  FILE_ATTRIBUTE_TAG_INFO tag{};
  FILE_STANDARD_INFO info{};
  FILE_ID_128 zero{};
  DWORD flags{};
  if(h==INVALID_HANDLE_VALUE || !h || GetFileType(h)!=FILE_TYPE_DISK ||
     !GetHandleInformation(h,&flags) || (flags&HANDLE_FLAG_INHERIT) ||
     !GetFileInformationByHandleEx(h,FileAttributeTagInfo,&tag,sizeof tag) ||
     tag.ReparseTag || (tag.FileAttributes&(FILE_ATTRIBUTE_REPARSE_POINT|FILE_ATTRIBUTE_DIRECTORY)) ||
     !GetFileInformationByHandleEx(h,FileStandardInfo,&info,sizeof info) ||
     info.Directory || info.DeletePending || info.NumberOfLinks!=1 ||
     !GetFileInformationByHandleEx(h,FileIdInfo,&id,sizeof id) ||
     !id.VolumeSerialNumber || !memcmp(&zero,&id.FileId,sizeof zero) ||
     !GetFileSizeEx(h,&sz) || sz.QuadPart!=info.EndOfFile.QuadPart ||
     sz.QuadPart<=0 || sz.QuadPart>max_bytes) return false;
  n=sz.QuadPart;
  return true;
}
bool same_file(const FILE_ID_INFO& a,const FILE_ID_INFO& b){
  return a.VolumeSerialNumber==b.VolumeSerialNumber &&
    !memcmp(a.FileId.Identifier,b.FileId.Identifier,sizeof a.FileId.Identifier);
}
bool current_cursor(HANDLE h,LONGLONG expected){
  LARGE_INTEGER no_move{},current{};
  return SetFilePointerEx(h,no_move,&current,FILE_CURRENT) && current.QuadPart==expected;
}
bool describe_fixed_read(HANDLE h,const pin& expected,BYTE* private_scratch,DWORD capacity){
  FILE_ID_INFO id{};
  LONGLONG n{};
  if(!private_scratch || !identify(h,id,n) || n!=expected.bytes ||
     !same_file(id,expected.id) || n>capacity || !current_cursor(h,0)) return false;
  DWORD size=static_cast<DWORD>(n),got{},extra=1;
  BYTE end{};
  std::array<BYTE,32> sha{};
  bool read_ok=ReadFile(h,private_scratch,size,&got,nullptr) && got==size &&
        ReadFile(h,&end,1,&extra,nullptr) && !extra &&
        BCryptHash(BCRYPT_SHA256_ALG_HANDLE,nullptr,0,private_scratch,got,sha.data(),
                   static_cast<ULONG>(sha.size()))==0 && sha==expected.digest;
  SecureZeroMemory(private_scratch,size);
  FILE_ID_INFO after{};
  LONGLONG final_n{};
  return read_ok && current_cursor(h,n) && identify(h,after,final_n) &&
    same_file(after,id) && final_n==n;
}
template<class T> bool token_info(HANDLE h,TOKEN_INFORMATION_CLASS cls,T& out){
  DWORD n{};
  return GetTokenInformation(h,cls,&out,static_cast<DWORD>(sizeof out),&n) && n==sizeof out;
}
bool same_luid(const LUID& a,const LUID& b){return a.HighPart==b.HighPart && a.LowPart==b.LowPart;}
struct token_pin { LUID id{},auth{},modified{}; };
bool current_ordinary_token(PSID expected,token_pin& out){
  // A trusted in-process bridge must supply a still-live registered ordinary
  // SID from authenticated admission, never an untrusted numeric PID/path/SID.
  if(!expected || !IsValidSid(expected)) return false;
  handle effective;
  if(OpenThreadToken(GetCurrentThread(),TOKEN_QUERY,TRUE,&effective.h) ||
     GetLastError()!=ERROR_NO_TOKEN) return false;
  handle primary;
  if(!OpenProcessToken(GetCurrentProcess(),TOKEN_QUERY,&primary.h))return false;
  TOKEN_ELEVATION elevated{};
  TOKEN_STATISTICS stats{};
  if(!token_info(primary.h,TokenElevation,elevated) || elevated.TokenIsElevated ||
     !token_info(primary.h,TokenStatistics,stats) || stats.TokenType!=TokenPrimary) return false;
  alignas(void*) std::array<BYTE,8192> u{},g{};
  DWORD un{},gn{};
  if(!GetTokenInformation(primary.h,TokenUser,u.data(),static_cast<DWORD>(u.size()),&un) ||
     un<sizeof(TOKEN_USER) || un>u.size() ||
     !EqualSid(expected,reinterpret_cast<const TOKEN_USER*>(u.data())->User.Sid) ||
     !GetTokenInformation(primary.h,TokenGroups,g.data(),static_cast<DWORD>(g.size()),&gn) ||
     gn<offsetof(TOKEN_GROUPS,Groups) || gn>g.size())return false;
  const auto* groups=reinterpret_cast<const TOKEN_GROUPS*>(g.data());
  if(groups->GroupCount>(gn-offsetof(TOKEN_GROUPS,Groups))/sizeof(SID_AND_ATTRIBUTES)) return false;
  alignas(void*) std::array<BYTE,SECURITY_MAX_SID_SIZE> admin{};
  DWORD an=static_cast<DWORD>(admin.size());
  if(!CreateWellKnownSid(WinBuiltinAdministratorsSid,nullptr,admin.data(),&an))return false;
  for(DWORD i=0;i<groups->GroupCount;i++)
    if(EqualSid(admin.data(),groups->Groups[i].Sid))return false;  // also excludes filtered admins
  out={stats.TokenId,stats.AuthenticationId,stats.ModifiedId};
  return true;
}
// No registration provider implemented here. Before invocation a separate
// trusted carrier must authenticate an active lease, bind this process and the
// exact held object+digest to the current attempt, prove original came through
// approved protected ancestry with no writer/deleter and a dedicated sync read
// cursor, and impose a bounded worker lifetime. This wrapper opens no pathname,
// consumes no authorization, does not launch/stop ETW, and closes no borrowed
// handle. The returned bit is local evidence consistency only, never admission.
bool observe_registered_readonly(PSID expected_ordinary_sid,HANDLE already_held,
        const pin& expected,BYTE* private_scratch,DWORD capacity){
   token_pin a{},b{};
   return current_ordinary_token(expected_ordinary_sid,a) &&
      describe_fixed_read(already_held,expected,private_scratch,capacity) &&
      current_ordinary_token(expected_ordinary_sid,b) && same_luid(a.id,b.id) &&
      same_luid(a.auth,b.auth) && same_luid(a.modified,b.modified);
}
} // namespace q03file

#ifdef DF_Q03_FILE_OBSERVER_HOSTED_FIXTURE
namespace fixture {
using namespace q03file;
constexpr BYTE fixed[]={0x51,0x30,0x33,0x46,0x49,0x4c,0x45,0x00,0x80,0x01,0x10};
BYTE scratch[sizeof fixed]{};
constexpr wchar_t name[]=L"q03-file-observer-fixture-root";
constexpr wchar_t source[]=L"q03-file-observer-fixture-root\\a.bin";
constexpr wchar_t twin[]=L"q03-file-observer-fixture-root\\twin.bin";
struct directory {
 bool own=false;
 ~directory(){if(own){DeleteFileW(source);DeleteFileW(twin);RemoveDirectoryW(name);}}
};
bool write_new_known(const wchar_t* path){
 handle h;h.h=CreateFileW(path,GENERIC_WRITE,0,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr);
 DWORD written{};
 return h && WriteFile(h.h,fixed,sizeof fixed,&written,nullptr) && written==sizeof fixed && FlushFileBuffers(h.h);
}
bool read_open(const wchar_t* path,handle& h){
 h.h=CreateFileW(path,GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,FILE_FLAG_OPEN_REPARSE_POINT,nullptr);
 return static_cast<bool>(h);
}
bool parse_unsigned(const wchar_t* value,ULONGLONG& out){
 if(!value || !*value)return false;
 for(const wchar_t* q=value;*q;++q)if(*q<L'0' || *q>L'9')return false;
 errno=0; wchar_t* end=nullptr;
 out=_wcstoui64(value,&end,10);
 return out && end && !*end && !errno;
}
int from_hex(wchar_t c){
 if(c>=L'0' && c<=L'9')return c-L'0';
 if(c>=L'a' && c<=L'f')return c-L'a'+10;
 return -1;
}
bool fixed_digest(pin& expected){
 expected.bytes=sizeof fixed;
 return BCryptHash(BCRYPT_SHA256_ALG_HANDLE,nullptr,0,const_cast<BYTE*>(fixed),
                  sizeof fixed,expected.digest.data(),static_cast<ULONG>(expected.digest.size()))==0;
}
int child(int argc,wchar_t** argv){
 // Private synthetic fixture only: receives one parent-whitelisted inherited
 // read handle for exact known bytes; no path, no output content, no role grant.
 ULONGLONG ref{},volume{};
 if(argc!=5 || wcscmp(argv[1],L"--parent-fixture-child") ||
    !parse_unsigned(argv[2],ref) || !parse_unsigned(argv[3],volume) ||
    !argv[4] || wcslen(argv[4])!=32)return 61;
 HANDLE r=reinterpret_cast<HANDLE>(static_cast<ULONG_PTR>(ref));
 pin expected{};
 expected.id.VolumeSerialNumber=volume;
 for(unsigned i=0;i<16;i++){
  const int a=from_hex(argv[4][i*2]),b=from_hex(argv[4][i*2+1]);
  if(a<0 || b<0)return 62;
  expected.id.FileId.Identifier[i]=static_cast<BYTE>(a*16+b);
 }
 DWORD flags{};
 if(!fixed_digest(expected) || !GetHandleInformation(r,&flags) ||
    !SetHandleInformation(r,HANDLE_FLAG_INHERIT,0))return 63;
 const bool okay=describe_fixed_read(r,expected,scratch,sizeof scratch);
 return CloseHandle(r) && okay ? 0 : 65;
}
struct attributes {
 LPPROC_THREAD_ATTRIBUTE_LIST list=nullptr;
 bool ready=false;
 ~attributes(){
  if(ready)DeleteProcThreadAttributeList(list);
  if(list)HeapFree(GetProcessHeap(),0,list);
 }
};
bool isolated_observer(HANDLE current,const pin& expected){
 handle passed,process,thread;
 if(!DuplicateHandle(GetCurrentProcess(),current,GetCurrentProcess(),&passed.h,
                     0,TRUE,DUPLICATE_SAME_ACCESS))return false;
 attributes a;
 SIZE_T size{};
 InitializeProcThreadAttributeList(nullptr,1,0,&size);
 if(!size)return false;
 a.list=static_cast<LPPROC_THREAD_ATTRIBUTE_LIST>(HeapAlloc(GetProcessHeap(),0,size));
 if(!a.list || !InitializeProcThreadAttributeList(a.list,1,0,&size))return false;
 a.ready=true;
 if(!UpdateProcThreadAttribute(a.list,0,PROC_THREAD_ATTRIBUTE_HANDLE_LIST,
                              &passed.h,sizeof passed.h,nullptr,nullptr))return false;
 wchar_t module[32768]{};
 DWORD l=GetModuleFileNameW(nullptr,module,static_cast<DWORD>(std::size(module)));
 if(!l || l>=std::size(module))return false;
 std::wstring command=L"\""+std::wstring(module)+L"\" --parent-fixture-child "+
    std::to_wstring(static_cast<ULONGLONG>(reinterpret_cast<ULONG_PTR>(passed.h)))+L" "+
    std::to_wstring(expected.id.VolumeSerialNumber)+L" ";
 const wchar_t digits[]=L"0123456789abcdef";
 for(const auto octet:expected.id.FileId.Identifier){
   command.push_back(digits[octet>>4]);command.push_back(digits[octet&15]);
 }
 STARTUPINFOEXW start{};
 start.StartupInfo.cb=sizeof start;
 start.lpAttributeList=a.list;
 PROCESS_INFORMATION pi{};
 if(!CreateProcessW(module,command.data(),nullptr,nullptr,TRUE,EXTENDED_STARTUPINFO_PRESENT,
                    nullptr,nullptr,&start.StartupInfo,&pi))return false;
 process.h=pi.hProcess;thread.h=pi.hThread;
 const DWORD wait=WaitForSingleObject(process.h,5000);
 if(wait!=WAIT_OBJECT_0){
   if(TerminateProcess(process.h,67))WaitForSingleObject(process.h,5000);
   return false;
 }
 DWORD exit_code{};
 // Shared cursor seen at EOF by parent demonstrates the nominated same open
 // survived across processes. This is NOT independent policy/identity.
 return pi.dwProcessId && pi.dwProcessId!=GetCurrentProcessId() &&
    GetExitCodeProcess(process.h,&exit_code) && exit_code==0 && current_cursor(current,expected.bytes);
}
int run(){
 wchar_t cwd[32768]{};
 const DWORD len=GetCurrentDirectoryW(static_cast<DWORD>(std::size(cwd)),cwd);
 if(!len || len>=std::size(cwd))return 9;
 const auto* base=wcsrchr(cwd,L'\\');
 if(!base || wcsncmp(base+1,L"df-q03-file-observer-",21))return 9;
 directory d;
 if(!CreateDirectoryW(name,nullptr))return 10;
 d.own=true;
 if(!write_new_known(source) || !write_new_known(twin))return 11;
 handle anchor,held,alternate;
 if(!read_open(source,anchor) || !read_open(twin,alternate))return 12;
 held.h=ReOpenFile(anchor.h,GENERIC_READ,FILE_SHARE_READ,FILE_FLAG_OPEN_REPARSE_POINT);
 if(!held)return 13;
 pin expected{};
 if(!identify(anchor.h,expected.id,expected.bytes) || expected.bytes!=sizeof fixed ||
    !fixed_digest(expected))return 14;
 // Only against this short-lived, exclusively managed synthetic reader.
 DWORD n=9;
 if(WriteFile(held.h,fixed,1,&n,nullptr) || GetLastError()!=ERROR_ACCESS_DENIED || n!=0)return 15;
 // Equal contents are not sufficient: compare the held file identity.
 if(describe_fixed_read(alternate.h,expected,scratch,sizeof scratch))return 16;
 // Missing trusted role input is refused without advancing the file cursor.
 if(observe_registered_readonly(nullptr,held.h,expected,scratch,sizeof scratch) || !current_cursor(held.h,0))return 17;
 if(!isolated_observer(held.h,expected))return 18;
 // A duplicate start without a fresh approved cursor is denied by position.
 if(describe_fixed_read(held.h,expected,scratch,sizeof scratch))return 19;
 return 0;
}
} // namespace fixture
int wmain(int argc,wchar_t** argv){
 if(argc!=1)return fixture::child(argc,argv);
 const int rc=fixture::run();
 if(rc){ std::printf("DF_Q03_FILE_OBSERVER_HOLD code=%d\n",rc); return rc; }
 std::puts("DF_Q03_FILE_OBSERVER_RESULT fixture_only=1 checks=5 read_write_denied=1 separate_reader_process=1 same_held_fileid_bytes_sha_eof=1 identical_bytes_different_object_denied=1 missing_role_denied=1 cursor_reuse_denied=1 separate_identity=0 trusted_custody=0 starts_etw=0 positive_loss=0 qualified=0");
 return 0;
}
#endif
