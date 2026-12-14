#if !defined(NC05_OFFLINE_TEST) || !defined(__linux__) || defined(_WIN32) || defined(NDEBUG)
#error inert synthetic Linux test only
#endif
#include "nc05_guard_ports_r1.h"
#include <assert.h>
#include <pthread.h>
#include <string.h>
#include <stdlib.h>
static struct df_nc05_native_registration_r1 r;
static struct df_nc05_use_session_r1 s;
static sqlite3 *db;
static int mode, n, rejected, retired, acquired;
BOOL df_nc05_protected_acquire_slot_r1(struct df_nc05_guard_proof_r1 *out) {
    acquired++;
    if (mode==1) return FALSE;
    assert(sqlite3_open_v2(":memory:",&db,6,NULL)==SQLITE_OK);
    out->original=r; out->session.ledger=db;
    out->session.binding[0]=3;
    out->session.not_before=10;
    out->session.generation=1;
    out->session.expires=20;
    out->ticket[0]=4;
    if(mode==2) out->original.expected.process_birth.dwLowDateTime++;
    if(mode==3) out->original.registration[2]++;
    if(mode==4) out->session.generation=0;
    if(mode==5) out->ticket[0]=0;
    return TRUE;
}
void df_nc05_protected_reject_slot_r1(void){
    assert(sqlite3_close(db)==SQLITE_OK); rejected++;
}
int64_t df_nc05_protected_recheck_slot_r1(const BYTE ticket[32],
    const struct df_nc05_native_registration_r1 *reg,const struct df_nc05_use_session_r1 *ss){
    assert(ticket[0]==4 && reg->profile[0]==1 && ss->ledger==db && ss->generation==1);
    ++n;
    if(mode==6) return 20;
    if(mode==7 && n==2) return 0;
    if(mode==8 && n==3) return 10;
    if(mode==9 && n==4) return 20;
    if(mode==10 && n==5) return 0;
    if(mode==19 && n==2) {
        assert(df_nc05_control_current_r1(&s)==0);
        df_nc05_control_fixed_fixture_only_r1();
        df_nc05_control_leave_r1();
        assert(!retired);
    }
    return 9+n;
}
BOOL df_nc05_protected_nc05_only_at_use_r1(void){abort();}
BOOL df_nc05_protected_retire_controller_r1(const BYTE ticket[32], BOOL q, BOOL closed){
    assert(q && closed && ticket[0]==4); retired++; return TRUE;
}
BOOL df_nc05_control_hash_r1(const BYTE *a,size_t b,BYTE out[32]){
    (void)a; (void)b; (void)out; abort();
}
static void *wrong(void *arg){
    (void)arg;
    assert(!df_nc05_control_enter_r1(&r,&r.expected,&s));
    assert(!df_nc05_control_current_r1(&s));
    df_nc05_control_fixed_fixture_only_r1();
    df_nc05_control_leave_r1();
    return NULL;
}
int main(int argc,char**argv){
    struct df_nc05_use_session_r1 copy;
    pthread_t other;
    assert(argc==2);
    mode=atoi(argv[1]); assert(mode>=0 && mode<20);
    r.abi=1;
    r.expected.process_id=3;r.expected.session_id=2;
    r.expected.process_birth.dwLowDateTime=1;
    r.expected.sid_size=12;r.expected.sid[0]=1;r.expected.sid[1]=1;
    r.profile[0]=r.schedule[0]=r.release[0]=r.host_epoch[0]=1;
    r.attempt[0]=r.registration[0]=r.prearmed_observer[0]=r.protected_fixture[0]=1;
    if(mode>=1 && mode<=6){
        assert(!df_nc05_control_enter_r1(&r,&r.expected,&s));
        assert(!s.ledger && rejected==(mode==1?0:1));
        wrong(NULL);assert(!retired && acquired==1);return 0;
    }
    assert(df_nc05_control_enter_r1(&r,&r.expected,&s)==TRUE);
    assert(n==1);
    if(mode==11) {
        assert(!pthread_create(&other,NULL,wrong,NULL));
        assert(!pthread_join(other,NULL));assert(!retired && n==1);
    }
    copy=s;
    if(mode==12) s.ledger=NULL;
    if(mode==13) s.binding[20]++;
    if(mode==14) s.generation++;
    if(mode==15) s.not_before++;
    if(mode==16) s.expires++;
    if((mode>=12 && mode<=17) || mode==7){
        assert(!df_nc05_control_current_r1(mode==17?&copy:&s));
        s=copy;assert(!df_nc05_control_current_r1(&s));
    } else {
        assert(df_nc05_control_current_r1(&s)==11);
        if(mode==8) assert(!df_nc05_control_current_r1(&s));
        else {
            assert(df_nc05_control_current_r1(&s)==12);
            if(mode==9) assert(!df_nc05_control_current_r1(&s));
            else {
                assert(df_nc05_control_current_r1(&s)==13);
                if(mode==18) assert(!df_nc05_control_current_r1(&s));
                df_nc05_control_fixed_fixture_only_r1();
                df_nc05_control_fixed_fixture_only_r1();
                assert(n==(mode==18?4:5));
            }
        }
    }
    df_nc05_control_leave_r1();wrong(NULL);
    assert(acquired==1 && !rejected && retired==1); return 0;
}
