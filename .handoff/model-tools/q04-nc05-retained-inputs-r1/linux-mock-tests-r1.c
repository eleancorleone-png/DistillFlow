/* This block follows shim, public declarations and exact implementation. */
static const struct df_dual_owned_r2 pair={P,NULL,86,{177,9}};
static void reset(void) {
    g.waits[0]=g.waits[1]=WAIT_TIMEOUT;
    g.ticks[0]=1; g.ticks[1]=2; g.ticks[2]=3;
    g.pid=86; g.birth=177; g.why=6;
    g.nw=g.nt=g.nopen=g.nquery=g.ncompare=g.nclose=0;
    g.times_ok=g.open_ok=g.query_ok=g.match=g.close_ok=1;
    g.opened=F; g.query_size=sizeof(TOKEN_TYPE); g.token_type=TokenPrimary;
}
static unsigned cases;
static void expect(const struct df_dual_owned_r2 *p,HANDLE ref,ULONGLONG end,
                   enum df_dual_assoc_status_r1 expected,DWORD e,
                   int nopen,int ncompare,int nclose) {
    DWORD why=9000;
    assert(df_dual_compare_current_primary_r1(p,ref,end,&why)==expected);
    assert(why==e && g.nopen==nopen && g.ncompare==ncompare && g.nclose==nclose);
    ++cases;
}
int main(void) {
    reset(); expect(&pair,R,15,DF_DUAL_ASSOC_MATCH_R1,0,1,1,1);
    reset(); expect(NULL,R,15,DF_DUAL_ASSOC_BAD_INPUT_R1,0,0,0,0);
    reset(); expect(&pair,NULL,15,DF_DUAL_ASSOC_BAD_INPUT_R1,0,0,0,0);
    reset(); expect(&pair,(HANDLE)(ULONG_PTR)-1,15,DF_DUAL_ASSOC_BAD_INPUT_R1,0,0,0,0);
    reset(); expect(&pair,P,15,DF_DUAL_ASSOC_BAD_INPUT_R1,0,0,0,0);
    reset(); expect(&pair,R,1,DF_DUAL_ASSOC_DEADLINE_R1,0,0,0,0);
    reset(); expect(&pair,R,2,DF_DUAL_ASSOC_DEADLINE_R1,0,0,0,0);
    reset(); expect(&pair,R,3,DF_DUAL_ASSOC_DEADLINE_R1,0,1,1,1);
    reset(); g.waits[0]=WAIT_OBJECT_0;
    expect(&pair,R,15,DF_DUAL_ASSOC_PROCESS_EXITED_R1,0,0,0,0);
    reset(); g.waits[1]=WAIT_OBJECT_0;
    expect(&pair,R,15,DF_DUAL_ASSOC_PROCESS_EXITED_R1,0,1,1,1);
    reset(); g.waits[0]=WAIT_FAILED;
    expect(&pair,R,15,DF_DUAL_ASSOC_PROCESS_UNAVAILABLE_R1,6,0,0,0);
    reset(); g.pid=2; expect(&pair,R,15,DF_DUAL_ASSOC_PROCESS_PIN_R1,0,0,0,0);
    reset(); g.birth=2; expect(&pair,R,15,DF_DUAL_ASSOC_PROCESS_PIN_R1,0,0,0,0);
    reset(); g.times_ok=0; expect(&pair,R,15,DF_DUAL_ASSOC_PROCESS_UNAVAILABLE_R1,6,0,0,0);
    reset(); g.open_ok=0; g.why=5;
    expect(&pair,R,15,DF_DUAL_ASSOC_OPEN_DENIED_R1,5,1,0,0);
    reset(); g.open_ok=0; expect(&pair,R,15,DF_DUAL_ASSOC_OPEN_UNAVAILABLE_R1,6,1,0,0);
    reset(); g.opened=R; expect(&pair,R,15,DF_DUAL_ASSOC_TOKEN_UNAVAILABLE_R1,0,1,0,0);
    reset(); g.opened=P; expect(&pair,R,15,DF_DUAL_ASSOC_TOKEN_UNAVAILABLE_R1,0,1,0,0);
    reset(); g.query_ok=0; expect(&pair,R,15,DF_DUAL_ASSOC_TOKEN_UNAVAILABLE_R1,6,1,0,1);
    reset(); g.query_size=0; expect(&pair,R,15,DF_DUAL_ASSOC_TOKEN_UNAVAILABLE_R1,0,1,0,1);
    reset(); g.token_type=TokenImpersonation;
    expect(&pair,R,15,DF_DUAL_ASSOC_NOT_PRIMARY_R1,0,1,0,1);
    reset(); g.match=0; expect(&pair,R,15,DF_DUAL_ASSOC_NO_OBJECT_MATCH_R1,0,1,1,1);
    reset(); g.close_ok=0; expect(&pair,R,15,DF_DUAL_ASSOC_CLOSE_UNKNOWN_R1,6,1,1,1);
    reset(); g.match=0; g.close_ok=0;
    expect(&pair,R,15,DF_DUAL_ASSOC_CLOSE_UNKNOWN_R1,6,1,1,1);
    assert(cases==24); printf("mocked C cases: %u/24\n",cases);
    return 0;
}
