/* Synthetic Linux only. Execute in a fresh private temporary directory.
   No OS target, runtime identity, server, role or production effects. */
#if !defined(__linux__) || !defined(NC05_OFFLINE_TEST) || defined(_WIN32) || defined(NDEBUG)
#error test_only
#endif
#include "nc05_guard_ports_r1.h"
#include <assert.h>
#include <openssl/sha.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static int mode, called, notices, checks, opens, hashes, quarantine, closed;
static struct df_nc05_guard_proof_r1 fixture;
static sqlite3_stmt *held;
BOOL df_nc05_protected_acquire_slot_r1(struct df_nc05_guard_proof_r1 *out)
{
    assert(++opens==1);
    *out=fixture;
    return TRUE;
}
void df_nc05_protected_reject_slot_r1(void) {abort();}
int64_t df_nc05_protected_recheck_slot_r1(const BYTE ticket[32],
    const struct df_nc05_native_registration_r1 *reg,
    const struct df_nc05_use_session_r1 *s)
{
    assert(ticket[0]==9 && reg->abi==1 && s->ledger==fixture.session.ledger);
    checks++;
    if(mode==1 && checks==5) return 20;
    if(mode==2 && checks==5) return 0;
    if(mode==3 && checks==5) return 11;
    if(mode==4 && checks==5)
        assert(sqlite3_prepare_v2(s->ledger,"SELECT 1",-1,&held,NULL)==SQLITE_OK);
    return 10+checks;
}
BOOL df_nc05_control_hash_r1(const BYTE *p,size_t n,BYTE out[32])
{
    assert(SHA256(p,n,out)!=NULL);
    hashes++;
    if(mode==5 && hashes==2) out[1]^=1;
    return !(mode==6 && hashes==2);
}
BOOL df_nc05_protected_nc05_only_at_use_r1(void)
{
    assert(++called==1 && checks==5 && hashes==2);
    assert(sqlite3_txn_state(fixture.session.ledger,"main")==SQLITE_TXN_WRITE);
    if(mode==7) return FALSE;
    if(mode==8) return 2;
    return TRUE;
}
BOOL df_nc05_protected_retire_controller_r1(const BYTE ticket[32],BOOL q,BOOL c)
{
    assert(++notices==1 && ticket[0]==9);
    quarantine=q; closed=c;
    return mode!=9;
}
int main(int argc,char **argv)
{
    sqlite3 *db=NULL;
    struct df_nc05_native_registration_r1 *r=&fixture.original;
    struct df_nc05_native_identity_r1 *i=&r->expected;
    assert(argc==2);
    mode=atoi(argv[1]);
    assert(mode>=0 && mode<=9);
    r->abi=1;
    r->profile[0]=1; r->schedule[0]=2; r->release[0]=3; r->host_epoch[0]=4;
    r->attempt[0]=5; r->registration[0]=6; r->prearmed_observer[0]=7; r->protected_fixture[0]=8;
    i->process_id=31; i->session_id=1; i->sid_size=12;
    i->process_birth.dwLowDateTime=11;
    i->token_id.LowPart=12; i->authentication_id.LowPart=13; i->modified_id.LowPart=14;
    i->sid[0]=1; i->sid[1]=1; i->sid[7]=5; i->sid[8]=21;
    fixture.ticket[0]=9; fixture.session.binding[0]=10;
    fixture.session.generation=7; fixture.session.not_before=10; fixture.session.expires=20;
    assert(sqlite3_open_v2("fixture.sqlite",&db,6,NULL)==SQLITE_OK);
    fixture.session.ledger=db;
    assert(sqlite3_exec(db,"CREATE TABLE nc05(id INTEGER PRIMARY KEY CHECK(id=1), binding BLOB NOT NULL, "
          "generation INTEGER NOT NULL, revoked INTEGER NOT NULL, phase TEXT NOT NULL, "
          "tick INTEGER, receipt BLOB) STRICT;"
          "INSERT INTO nc05 VALUES(1,x'0a00000000000000000000000000000000000000000000000000000000000000',7,0,'READY',NULL,NULL)",
          NULL,NULL,NULL)==SQLITE_OK);
    df_nc05_native_attempt_frozen_fixture_once_r1(r,i);
    assert(opens==1 && checks==5 && notices==1);
    assert(called==(mode==0 || mode>=7));
    assert(quarantine==(mode!=0 && mode!=9));
    assert(closed==(mode!=4));
    df_nc05_control_leave_r1();
    df_nc05_control_fixed_fixture_only_r1();
    assert(opens==1 && checks==5 && notices==1 && called==(mode==0 || mode>=7));
    /* In BUSY mode the quarantined DB remains process-private until exit.
       The test intentionally never retries close. */
    printf("mode=%d inert_marker=%d quarantine_requested=%d close=%d retired_reply=%d\n",
        mode,called,quarantine,closed,mode!=9);
    return 0;
}
