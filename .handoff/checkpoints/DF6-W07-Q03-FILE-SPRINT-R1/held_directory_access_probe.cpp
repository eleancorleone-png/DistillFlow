#include "held_directory_access_r1.h"
#include <cstdio>
#include <cwchar>
using namespace df6::q03_directory;
// Diagnostic: operates only on one specifically supplied existing directory;
// caller must scope it to the historical synthetic root. No writes or capture.
int wmain(int argc,wchar_t** argv) {
    if(argc!=2 || !argv[1] || !*argv[1]) return 2;
    HANDLE h=CreateFileW(argv[1],READ_CONTROL|FILE_READ_ATTRIBUTES,
                         FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,nullptr,
                         OPEN_EXISTING,FILE_FLAG_BACKUP_SEMANTICS|FILE_FLAG_OPEN_REPARSE_POINT,nullptr);
    if(h==INVALID_HANDLE_VALUE) return 3;
    HANDLE primary=nullptr, query=nullptr;
    auto dispose=[&](){ if(query) CloseHandle(query); if(primary) CloseHandle(primary); CloseHandle(h); };
    HANDLE thread=nullptr;
    if(OpenThreadToken(GetCurrentThread(),TOKEN_QUERY,TRUE,&thread)){
        CloseHandle(thread); dispose(); return 4;
    }
    if(GetLastError()!=ERROR_NO_TOKEN ||
       !OpenProcessToken(GetCurrentProcess(),TOKEN_QUERY|TOKEN_DUPLICATE,&primary) ||
       !DuplicateToken(primary,SecurityImpersonation,&query)){dispose();return 4;}
    FILE_ID_INFO id{};
    snapshot s{};
    if(!read_id(h,id) || inspect(h,query,id,s)!=status::snapshot_only){
        std::printf("snapshot=unknown win32=%lu\n",s.win32);
        dispose();return 5;
    }
    // No path, account SID, volume serial or file ID in the portable receipt.
    for(std::size_t i=0;i<candidate_rights.size();++i)
       std::printf("right_0x%08lX=%s\n",candidate_rights[i],
           s.values[i]==decision::allowed?"allowed":"denied");
    std::puts("snapshot_only=true effect_test=false source_root_commissioned=false capture=false");
    dispose();
    return 0;
}
