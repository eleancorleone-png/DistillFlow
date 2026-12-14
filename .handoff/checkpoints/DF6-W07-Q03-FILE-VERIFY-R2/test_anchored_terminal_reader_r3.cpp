#include "q03_file_anchored_terminal_reader_r3.h"
#include <cstdio>
#include <cstdlib>
using namespace df_q03_file;
static int a=1,b=2;
static FILE_ID_INFO pin{1,{2}};
static int opens=0,closes=0,checks=0,stops=0,keeper=0,fail=0;
DWORD GetFileType(HANDLE h){return (h==&a || h==&b)?FILE_TYPE_DISK:0;}
int GetHandleInformation(HANDLE,DWORD* flags){*flags=0;return 1;}
int GetFileInformationByHandleEx(HANDLE h,int mode,void* out,DWORD){
    if(mode==FileIdInfo){
        auto id=pin;
        if(h==&b && (fail==2 || (fail==5 && checks==3))) ++id.FileId.Identifier[0];
        *static_cast<FILE_ID_INFO*>(out)=id;return 1;
    }
    if(mode==FileAttributeTagInfo){
        *static_cast<FILE_ATTRIBUTE_TAG_INFO*>(out)={fail==6 && h==&b?FILE_ATTRIBUTE_REPARSE_POINT:0u,0u};
        return 1;
    }
    return 0;
}
HANDLE ReOpenFile(HANDLE h,DWORD access,DWORD sharing,DWORD flags){
    ++opens;
    if(h!=&a || access!=GENERIC_READ || sharing!=FILE_SHARE_READ || flags!=FILE_FLAG_OPEN_REPARSE_POINT)
        std::abort();
    return fail==1?INVALID_HANDLE_VALUE:&b;
}
int CloseHandle(HANDLE h){if(h!=&b) std::abort();++closes;return fail!=7;}
extern "C" keeper_outcome q03_file_keeper_observe_once_r1(HANDLE* held,const request* r,
    const read_lease* l,current_authority check,void* ctx,BYTE*,DWORD) noexcept {
    ++keeper;
    if(*held!=&b)std::abort();
    auto val=*held;*held=INVALID_HANDLE_VALUE;
    bool ok=check(ctx,*r,*l) && check(ctx,*r,*l) && check(ctx,*r,*l);
    bool closed=CloseHandle(val)!=0;
    return {ok?result::local_read_consistent:result::confirm_after_failed,true,ok,true,closed,0};
}
int main(){
    unsigned assertions=0;
    auto check=[&](bool x){++assertions;if(!x){std::fprintf(stderr,"failed %u\n",assertions);std::exit(1);}};
    auto stop=+[](void*,const request&) noexcept {++stops;return fail!=8;};
    auto current=+[](void*,const request&,const read_lease&) noexcept {++checks;return fail!=9;};
    request r{{1},{2},{pin,11,{3}}}; BYTE scratch[16]{};
    for(int mode=0;mode<10;++mode){
        fail=mode;opens=closes=checks=stops=keeper=0;
        anchored_terminal_reader_r3 x;
        check(x.arm(&a,r));
        auto h=x.open_once_after_stop(r,stop,nullptr);
        check(stops==1 && opens==(mode==8?0:1));
        check(x.open_once_after_stop(r,stop,nullptr)==INVALID_HANDLE_VALUE && stops==1);
        if(mode==1 || mode==2 || mode==6 || mode==8){
            check(h==INVALID_HANDLE_VALUE && closes==(mode==2||mode==6?1:0) && keeper==0);
            continue;
        }
        check(h==&b);
        read_lease l{}; l.original=mode==3?&a:&b;
        auto final=r;if(mode==4)++final.expected_original.bytes;
        auto out=x.observe_once(final,l,current,nullptr,scratch,sizeof(scratch));
        check(out.local_same_object==(mode==0));
        if(mode==0)check(out.terminal_bytes==11 && out.terminal_digest==r.expected_original.digest && checks==3);
        if(mode==3||mode==4)check(keeper==0 && checks==0);
        if(mode==5)check(checks==3 && keeper==1);
        check(closes==1);
        check(!x.observe_once(final,l,current,nullptr,scratch,sizeof(scratch)).local_same_object && closes==1);
    }
    std::printf("r3_shim_assertions=%u native_runtime=false etw=false trust=false\n",assertions);
}
