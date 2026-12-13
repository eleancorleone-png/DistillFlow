/* Pure isolated join test. Never invokes the OS-visible staging function.
 * No test setter is emitted in the compiled ordinary worker object. */
#include <assert.h>
#include <stdio.h>
#undef NDEBUG
#include <assert.h>
static void setup_join(struct df_nc05_dual_witness_plan_r1 *p) {
    memset(p,0,sizeof(*p));memset(&gate,0,sizeof(gate));
    gate.accepted=TRUE;gate.role=DF_DUAL_CLIENT;
    gate.me.sid_size=8;gate.me.process_id=100;
    gate.me.session_id=7;gate.me.process_birth.dwLowDateTime=33;
    gate.release[0]=0x51;gate.attempt[0]=0x52;
    memcpy(&p->executor,&gate.me,sizeof(gate.me));
    memcpy(p->release,gate.release,32);memcpy(p->attempt,gate.attempt,32);
}
int main(void) {
    struct df_nc05_dual_witness_plan_r1 p;
    unsigned i;
    for(i=0;i<10;i++) {
        enum df_nc05_dual_role_r1 claimed=DF_DUAL_CLIENT;
        setup_join(&p);
        switch(i) {
        case 0: break;
        case 1: gate.accepted=FALSE;break;
        case 2: p.release[31]++;break;
        case 3: p.attempt[31]++;break;
        case 4: p.executor.process_id++;break;
        case 5: p.executor.process_birth.dwLowDateTime++;break;
        case 6: p.executor.session_id++;break;
        case 7: p.executor.modified_id.LowPart++;break;
        case 8: claimed=DF_DUAL_SERVER;break;
        case 9: p.executor.sid[7]++;break;
        default: assert(0);
        }
        assert(df_dual_inert_stage_matches_plan_r2(claimed,&p)==(i==0));
    }
    puts("INERT_JOIN_ONLY 10/10; no Windows or physical staging");
    return 0;
}
