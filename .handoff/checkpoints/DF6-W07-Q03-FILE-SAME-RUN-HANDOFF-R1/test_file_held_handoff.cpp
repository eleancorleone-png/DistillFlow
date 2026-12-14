#include "q03_file_held_handoff_r2.h"
#include <cstdio>
#include <cstdlib>
using namespace df_q03_file;
static FILE_ID_INFO now{1,{2}};
static int sample_calls=0, deny_after=0, retired=0;
static bool fail_close=false, fail_probe=false;
DWORD GetFileType(HANDLE){return FILE_TYPE_DISK;}
int GetHandleInformation(HANDLE,DWORD* out){*out=0; return 1;}
int GetFileInformationByHandleEx(HANDLE,int,void* out,DWORD n){
    ++sample_calls;
    if (fail_probe || n!=sizeof(now)) return 0;
    auto v=now;
    if (deny_after==sample_calls) ++v.FileId.Identifier[0];
    *static_cast<FILE_ID_INFO*>(out)=v;
    return 1;
}
extern "C" keeper_outcome q03_file_keeper_observe_once_r1(HANDLE* h,const request* r,
    const read_lease* l,current_authority f,void* ctx,BYTE*,DWORD) noexcept {
    *h=INVALID_HANDLE_VALUE;
    const auto a=f(ctx,*r,*l) && f(ctx,*r,*l) && f(ctx,*r,*l);
    ++retired;
    return {a ? result::local_read_consistent : result::confirm_after_failed,true,a,true,!fail_close,0};
}
int main(){
    int total=0;
    auto check=[&](bool b){++total;if(!b){std::fprintf(stderr,"fail %d\n",total);std::exit(1);}};
    int local=42, other=89;
    BYTE scratch[8]{};
    request r{{1},{2},{now,4,{3}}};
    read_lease l{}; l.original=&local;
    auto allow=+[](void*,const request&,const read_lease&) noexcept {return true;};
    auto deny=+[](void*,const request&,const read_lease&) noexcept {return false;};
    for(int mode=0;mode<9;++mode){
        sample_calls=0; retired=0; fail_probe=false; fail_close=mode==4; deny_after=mode==3?4:0;
        held_file_origin_r2 kept;
        check(kept.pin_admitted_pre_stop(&local,r.attempt,r.session_generation,now));
        HANDLE h=mode==1?&other:&local;
        auto rr=r;
        if(mode==2) rr.session_generation[0]=9;
        if(mode==7) ++rr.expected_original.id.VolumeSerialNumber;
        if(mode==8) ++rr.expected_original.id.FileId.Identifier[0];
        auto out=kept.observe_terminal_once(&h,rr,l,mode==5?deny:allow,nullptr,scratch,sizeof(scratch));
        if(mode==0 || mode==6){
            check(out.local_same_object && out.terminal_digest==r.expected_original.digest &&
                out.terminal_bytes==4 && out.attempt==r.attempt && out.generation==r.session_generation &&
                out.object.VolumeSerialNumber==now.VolumeSerialNumber && retired==1);
            h=&local;
            check(!kept.observe_terminal_once(&h,rr,l,allow,nullptr,scratch,sizeof(scratch)).local_same_object && retired==1);
        } else {
            check(!out.local_same_object && out.terminal_bytes==0);
            if(mode==1 || mode==2 || mode==7 || mode==8) check(retired==0);
        }
    }
    fail_probe=true;
    held_file_origin_r2 unavailable;
    check(!unavailable.pin_admitted_pre_stop(&local,r.attempt,r.session_generation,now));
    std::printf("synthetic_adapter_assertions=%d windows=not_run etw=not_run custody=not_proven\n",total);
}
