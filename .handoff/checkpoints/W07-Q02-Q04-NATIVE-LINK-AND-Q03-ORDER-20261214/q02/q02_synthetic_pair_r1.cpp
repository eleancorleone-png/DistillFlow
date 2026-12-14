#include <windows.h>
namespace q02 { enum class Result { hold, metadata_only }; Result fixture_pair(HANDLE,HANDLE,const FILE_ID_INFO&) noexcept; }

// Staged synthetic metadata test: no standalone entry point and no ETW.
// An independently authorized harness must supply a new leaf in an exclusive,
// verified private scratch directory; never supply user or project paths.
// Cleanup is by owned handle, not by path. A cleanup error requires a hold.
int q02_synthetic_pair_r1(const wchar_t* fresh_leaf) noexcept {
 if(!fresh_leaf||!*fresh_leaf)return 10;
 HANDLE owner=CreateFileW(fresh_leaf,GENERIC_READ|GENERIC_WRITE|DELETE,0,nullptr,CREATE_NEW,FILE_ATTRIBUTE_TEMPORARY,nullptr);
 if(owner==INVALID_HANDLE_VALUE)return 11;
 HANDLE a=nullptr,b=nullptr,p=GetCurrentProcess(); FILE_ID_INFO id{};
 DWORD n=0; unsigned char data[4096]{}; int rc=12; bool ok=true;
 constexpr DWORD bytes=static_cast<DWORD>(sizeof(data));
 if(WriteFile(owner,data,bytes,&n,nullptr)&&n==bytes&&FlushFileBuffers(owner)&&GetFileInformationByHandleEx(owner,FileIdInfo,&id,sizeof id)&&DuplicateHandle(p,owner,p,&a,FILE_READ_ATTRIBUTES,FALSE,0)) {
  if(DuplicateHandle(p,owner,p,&b,FILE_READ_ATTRIBUTES,FALSE,0)) {
   FILE_ID_INFO wrong=id; wrong.FileId.Identifier[0]^=1;
   using namespace q02;
   if(fixture_pair(a,b,id)!=Result::metadata_only)rc=13;
   else if(fixture_pair(a,a,id)!=Result::hold)rc=14;
   else if(fixture_pair(a,b,wrong)!=Result::hold)rc=15;
   else rc=0;
   if(!CloseHandle(b))ok=false;
  }
  if(!CloseHandle(a))ok=false;
 }
 FILE_DISPOSITION_INFO d{}; d.DeleteFile=TRUE;
 if(!SetFileInformationByHandle(owner,FileDispositionInfo,&d,sizeof d))ok=false;
 if(!CloseHandle(owner))ok=false;
 return ok?rc:16;
}
