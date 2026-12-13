/* #16, second port. Issuer-side transaction adapter, not a Windows launcher.
 * Requires statically bound protected controller ports. No registration or
 * initialization API. Never recover PENDING or act on a returned receipt.
 * SQLite BEGIN IMMEDIATE serializes with #17 revoke on the same database.
 * https://www.sqlite.org/lang_transaction.html */
#include "nc05_at_use_r1.h"
#include <string.h>

typedef struct df_nc05_use_session_r1 Session;

static int nonzero(const BYTE *b)
{
    unsigned i;
    for (i=0;i<32;i++) if (b[i]) return 1;
    return 0;
}

static int exec_fixed(sqlite3 *db,const char *sql)
{
    return sqlite3_exec(db,sql,NULL,NULL,NULL)==SQLITE_OK;
}

static int exact(sqlite3 *db,const char *sql)
{
    sqlite3_stmt *st=NULL;
    int ok=sqlite3_prepare_v2(db,sql,-1,&st,NULL)==SQLITE_OK &&
        sqlite3_step(st)==SQLITE_ROW && sqlite3_column_int64(st,0)==1 &&
        sqlite3_step(st)==SQLITE_DONE;
    return sqlite3_finalize(st)==SQLITE_OK && ok;
}

static int begin_guard(Session *s)
{
    return exec_fixed(s->ledger,"BEGIN IMMEDIATE") &&
        exact(s->ledger,"SELECT count(*)=1 AND min(sql)= "
              "'CREATE TABLE nc05(id INTEGER PRIMARY KEY CHECK(id=1), binding BLOB NOT NULL, "
              "generation INTEGER NOT NULL, revoked INTEGER NOT NULL, phase TEXT NOT NULL, "
              "tick INTEGER, receipt BLOB) STRICT' FROM main.sqlite_schema") &&
        exact(s->ledger,"SELECT count(*)=1 FROM main.nc05");
}

static int bound(Session *s,const char *sql,int64_t tick,const BYTE *receipt,int update)
{
    sqlite3_stmt *st=NULL;
    int ok=sqlite3_prepare_v2(s->ledger,sql,-1,&st,NULL)==SQLITE_OK &&
        sqlite3_bind_blob(st,1,s->binding,32,SQLITE_STATIC)==SQLITE_OK &&
        sqlite3_bind_int64(st,2,s->generation)==SQLITE_OK &&
        (!receipt || (sqlite3_bind_int64(st,3,tick)==SQLITE_OK &&
            sqlite3_bind_blob(st,4,receipt,32,SQLITE_STATIC)==SQLITE_OK));
    if (ok && update)
        ok=sqlite3_step(st)==SQLITE_DONE && sqlite3_changes(s->ledger)==1;
    else if (ok)
        ok=sqlite3_step(st)==SQLITE_ROW && sqlite3_step(st)==SQLITE_DONE;
    return sqlite3_finalize(st)==SQLITE_OK && ok && !sqlite3_get_autocommit(s->ledger);
}

static int hash_record(Session *s,int64_t tick,BYTE out[32])
{
    static const BYTE domain[]="NC05.committed.v1";
    BYTE pre[sizeof(domain)-1+32+8];
    unsigned i;
    memcpy(pre,domain,sizeof(domain)-1);
    memcpy(pre+sizeof(domain)-1,s->binding,32);
    for(i=0;i<8;i++) pre[sizeof(pre)-1-i]=(BYTE)((uint64_t)tick>>(8*i));
    return df_nc05_control_hash_r1(pre,sizeof(pre),out)==TRUE && nonzero(out);
}

#define MATCH " WHERE id=1 AND binding=?1 AND generation=?2 AND revoked=0 "
#define EMPTY " AND tick IS NULL AND receipt IS NULL"

void df_nc05_native_attempt_frozen_fixture_once_r1(
    const struct df_nc05_native_registration_r1 *registration,
    const struct df_nc05_native_identity_r1 *identity)
{
    Session s={0};
    BYTE record[32]={0};
    int64_t first,consumed,now;
    if (!registration || !identity || registration->abi!=DF_NC05_NATIVE_ABI_R1 ||
        !nonzero(registration->profile) || !nonzero(registration->schedule) ||
        !nonzero(registration->release) || !nonzero(registration->host_epoch) ||
        !nonzero(registration->attempt) || !nonzero(registration->registration) ||
        !nonzero(registration->prearmed_observer) ||
        !nonzero(registration->protected_fixture) ||
        df_nc05_control_enter_r1(registration,identity,&s)!=TRUE) return;
    if (!s.ledger || !sqlite3_get_autocommit(s.ledger)) {
        df_nc05_control_leave_r1();
        return;
    }
    if (!nonzero(s.binding) || s.generation<=0 ||
        s.generation>=INT64_MAX || s.not_before<=0 || s.expires<=s.not_before ||
        !exec_fixed(s.ledger,"PRAGMA trusted_schema=OFF; PRAGMA synchronous=FULL") ||
        !exact(s.ledger,"SELECT trusted_schema=0 FROM pragma_trusted_schema") ||
        !exact(s.ledger,"SELECT synchronous=2 FROM pragma_synchronous") ||
        !exact(s.ledger,"SELECT journal_mode='delete' FROM pragma_journal_mode"))
        goto leave;
    if (!begin_guard(&s)) goto leave;
    first=df_nc05_control_current_r1(&s);
    if (first<s.not_before || first>=s.expires ||
        !bound(&s,"UPDATE main.nc05 SET phase='PENDING'" MATCH
               "AND phase='READY'" EMPTY,0,NULL,1) ||
        !exec_fixed(s.ledger,"COMMIT") || !begin_guard(&s)) goto leave;
    consumed=df_nc05_control_current_r1(&s);
    if (consumed<first || consumed>=s.expires || !hash_record(&s,consumed,record) ||
        !bound(&s,"UPDATE main.nc05 SET phase='CONSUMED',tick=?3,receipt=?4" MATCH
               "AND phase='PENDING'" EMPTY,consumed,record,1) ||
        !exec_fixed(s.ledger,"COMMIT") || !begin_guard(&s)) goto leave;
    /* No caller-provided receipt and no resume path into this interval. */
    if (!bound(&s,"SELECT id FROM main.nc05" MATCH
               "AND phase='CONSUMED' AND tick=?3 AND receipt=?4",consumed,record,0))
        goto leave;
    now=df_nc05_control_current_r1(&s);
    if (now>=consumed && now<s.expires && !sqlite3_get_autocommit(s.ledger))
        df_nc05_control_fixed_fixture_only_r1();
leave:
    /* Never roll back a durable PENDING or CONSUMED. The third transaction
       only reads. A failed/unknown commit is always reconcile-only. */
    if (s.ledger && !sqlite3_get_autocommit(s.ledger))
        (void)exec_fixed(s.ledger,"ROLLBACK");
    df_nc05_control_leave_r1();
}
