#include "nc05_server_channel_r1.h"
#include <stdlib.h>
#include <threads.h>
#include <assert.h>
#include <string.h>
typedef struct df_nc05_server_pin_r1 Pin;
DWORD tid=1;
ULONGLONG nowtick=10;
static int mode,calls,ends,q,x,y,z;
BOOL df_nc05_protected_server_snapshot_r1(HANDLE h,ULONGLONG limit,Pin *p) {
    (void)h;(void)limit;
    ++calls; memset(p,0,sizeof(*p));
    memset(&p->original,1,sizeof p->original);
    p->original.abi=1;p->original.expected.sid_size=12;
    p->controller_sid_size=12;p->controller_sid[0]=1;p->controller_sid[1]=1;
    p->executor=&x;p->deadline=90;
    if(mode==1)return FALSE;
    if(mode==2)p->deadline=101;
    if(mode==3)memcpy(p->controller_sid,p->original.expected.sid,12);
    if(mode==4)memset(p->original.attempt,0,32);
    if(mode==5 && calls==3) p->original.host_epoch[0]++;
    if(mode==6 && calls==3) return FALSE;
    if(mode==7 && calls==3) nowtick=85;
    return TRUE;
}
void df_nc05_protected_server_retire_r1(BOOL quarantine){ends++;q=quarantine;}
/* Same synthetic tid as the owner, but genuinely different TLS. Serial
 * thread creation + join; this does not test concurrent OS interlocks. */
static int foreign_end(void *unused){
    (void)unused;
    df_nc05_server_end_r1(TRUE);
    return 0;
}
int main(int argc,char**argv){
    Pin p={0},other={0}; BOOL ok;
    assert(argc==2);mode=atoi(argv[1]);
    ok=df_nc05_server_begin_r1(mode==8?10:100,&p);
    if((mode>=1&&mode<=4)||mode==8) {
        assert(!ok && ends==(mode>=2&&mode<=4) && (!ends||q));
        assert(!df_nc05_server_begin_r1(100,&p));return 0;
    }
    assert(ok);
    if(mode==9) assert(!df_nc05_server_still_current_r1(&p,&y,85));
    else {
        assert(df_nc05_server_still_current_r1(&p,NULL,90));
        if(mode==10) tid=2;
        if(mode==11) p.original.profile[0]++;
        if(mode==12) memcpy(&other,&p,sizeof p);
        ok=df_nc05_server_still_current_r1(mode==12?&other:&p,mode==13?&x:&y,85);
        assert(ok==(mode==0||mode>=14));
        if(mode==14)assert(!df_nc05_server_still_current_r1(&p,&z,85));
        if(mode==15)assert(!df_nc05_server_still_current_r1(&p,NULL,85));
        if(mode==16)assert(!df_nc05_server_still_current_r1(&p,&y,86));
        if(mode==17)assert(!df_nc05_server_begin_r1(90,&p));
        if(mode==0)assert(df_nc05_server_still_current_r1(&p,&y,80));
    }
    if(mode==10)tid=1;
    if(mode==19){
        tid=2;df_nc05_server_end_r1(TRUE);tid=1;
        assert(!ends && !df_nc05_server_still_current_r1(&p,&y,80));
    }
    if(mode==20){
        thrd_t worker;
        int ret=-1;
        assert(thrd_create(&worker,foreign_end,NULL)==thrd_success);
        assert(thrd_join(worker,&ret)==thrd_success && !ret);
        assert(!ends && !df_nc05_server_still_current_r1(&p,&y,80));
    }
    df_nc05_server_end_r1(mode==18);df_nc05_server_end_r1(FALSE);
    assert(ends==1 && q==(mode!=0));
    assert(!df_nc05_server_begin_r1(100,&p));
    assert(!df_nc05_server_still_current_r1(&p,&y,80));
    return 0;
}
