#include "nc05_dual_witness_policy_r1.h"
#undef NDEBUG
#include <assert.h>
#include <stdio.h>
static char peer, token;
static void seed(struct df_nc05_dual_witness_plan_r1 *p) {
    memset(p,0,sizeof(*p));
    p->held_peer_process=&peer; p->held_peer_primary_query=&token;
    p->release[0]=3; p->attempt[0]=4; p->deadline=2200;
    p->controller.sid_size=p->executor.sid_size=8;
    p->controller.sid[0]=p->executor.sid[0]=1;
    p->controller.sid[7]=3; p->executor.sid[7]=4;
    p->controller.process_id=1; p->executor.process_id=2;
    p->controller.session_id=7; p->executor.session_id=7;
    p->controller.process_birth.dwLowDateTime=7;
    p->executor.process_birth.dwLowDateTime=9;
}
int main(void) {
    struct df_nc05_dual_witness_plan_r1 p;
    unsigned k;
    BYTE req[168];
    for(k=0;k<13;k++) {
        seed(&p);
        switch(k) {
        case 0: break;
        case 1: p.executor.session_id=9; break; /* distinct session also permitted */
        case 2: p.executor.sid[7]=3; break;
        case 3: p.held_peer_process=NULL; break;
        case 4: p.held_peer_primary_query=NULL; break;
        case 5: p.held_peer_primary_query=&peer; break;
        case 6: p.deadline=1000; break;
        case 7: p.deadline=3001; break;
        case 8: p.attempt[0]=0; break;
        case 9: p.executor.sid_size=12; break;
        case 10: p.executor.process_id=1; break;
        case 11: p.executor.session_id=0; break;
        case 12: p.executor.process_birth.dwLowDateTime=0; break;
        default: assert(0);
        }
        assert(df_dual_plan_scope_r1(&p,1000,3000)==(k<=1));
    }
    df_dual_request_r1(req);
    assert(!memcmp(req,"NC05REQ1",8));
    for(k=8;k<168;k++) assert(req[k]==0xa5u);
    puts("SYNTHETIC_SCOPE_ONLY 14/14; not Windows, no endpoint");
    return 0;
}
