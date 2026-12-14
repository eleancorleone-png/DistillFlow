#include <windows.h>
namespace q02 { enum class Result { hold, metadata_only }; Result fixture_pair(HANDLE,HANDLE,const FILE_ID_INFO&) noexcept; }

// Staged synthetic metadata test: no standalone entry point and no ETW.
// An independently authorized harness must supply a new leaf in an exclusive,
// verified private scratch directory; never supply user or project paths.
// Cleanup is by owned handle, not by path. A cleanup error requires a hold.
static int owned_pair(const wchar_t* fresh_leaf, unsigned char (*returned)[8192]) noexcept {
 if(!fresh_leaf||!*fresh_leaf)return 10;
 HANDLE owner=CreateFileW(fresh_leaf,GENERIC_READ|GENERIC_WRITE|DELETE,0,nullptr,CREATE_NEW,FILE_ATTRIBUTE_TEMPORARY,nullptr);
 if(owner==INVALID_HANDLE_VALUE)return 11;
 HANDLE a=nullptr,b=nullptr,p=GetCurrentProcess(); FILE_ID_INFO id{};
 DWORD n=0; unsigned char data[4096]{}; int rc=12; bool ok=true;
 constexpr DWORD bytes=static_cast<DWORD>(sizeof(data));
 // R3 reuses the fixed 4096-byte range_adapter fixture. The metadata-only
 // entry keeps R1's zero payload and metadata-only duplicates.
 if(returned) {
  for(DWORD i=0;i<bytes;++i)data[i]=static_cast<unsigned char>((i*13u+(i>>8))&255u);
 }
 const DWORD access=returned?FILE_GENERIC_READ:FILE_READ_ATTRIBUTES;
 if(WriteFile(owner,data,bytes,&n,nullptr)&&n==bytes&&FlushFileBuffers(owner)&&GetFileInformationByHandleEx(owner,FileIdInfo,&id,sizeof id)&&DuplicateHandle(p,owner,p,&a,FILE_READ_ATTRIBUTES,FALSE,0)) {
  if(DuplicateHandle(p,owner,p,&b,access,FALSE,0)) {
   FILE_ID_INFO wrong=id; wrong.FileId.Identifier[0]^=1;
   using namespace q02;
   if(fixture_pair(a,b,id)!=Result::metadata_only)rc=13;
   else if(fixture_pair(a,a,id)!=Result::hold)rc=14;
   else if(fixture_pair(a,b,wrong)!=Result::hold)rc=15;
   else if(!returned)rc=0;
   else {
    // Same synchronous object -> shared cursor. One owner thread exclusively
    // controls both the seek and read; no second open, no retry, no event.
    LARGE_INTEGER pos{},start{},end{},zero{};
    pos.QuadPart=3072;
    constexpr DWORD request=static_cast<DWORD>(sizeof(*returned));
    DWORD got=0;
    if(!SetFilePointerEx(b,pos,&start,FILE_BEGIN)||start.QuadPart!=pos.QuadPart)rc=30;
    else if(!ReadFile(b,*returned,request,&got,nullptr)||got!=1024)rc=31;
    else if(!SetFilePointerEx(owner,zero,&end,FILE_CURRENT)||
            end.QuadPart!=start.QuadPart+got||end.QuadPart!=4096)rc=32;
    else if(fixture_pair(a,b,id)!=Result::metadata_only)rc=33;
    else rc=0;
   }
   if(!CloseHandle(b))ok=false;
  }
  if(!CloseHandle(a))ok=false;
 }
 FILE_DISPOSITION_INFO d{}; d.DeleteFile=TRUE;
 if(!SetFileInformationByHandle(owner,FileDispositionInfo,&d,sizeof d))ok=false;
 if(!CloseHandle(owner))ok=false;
 return ok?rc:16;
}

int q02_synthetic_pair_r1(const wchar_t* fresh_leaf) noexcept {
 return owned_pair(fresh_leaf,nullptr);
}

// Use only in the disposable fixture. On success only [0,1024) was read.
int q02_synthetic_range_r3(const wchar_t* fresh_leaf,unsigned char (&output)[8192]) noexcept {
 return owned_pair(fresh_leaf,&output);
}
