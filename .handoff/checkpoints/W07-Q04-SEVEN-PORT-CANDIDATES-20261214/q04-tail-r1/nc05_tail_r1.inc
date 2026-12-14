/* Include once, last, inside nc05_guard_r1.c. No standalone ABI.
 * Only for the one-process, one-attempt, non-resettable controller. An
 * argumentless leave cannot distinguish a stale caller if leases are reused.
 * No function pointers, executor-supplied target or runtime lookup.
 *
 * Both private symbols below MUST remain unresolved without a qualified
 * protected provider. The ticket identifies the existing exclusive outer
 * reservation inside the controller, never an authority or an operation.
 * The synchronous non-reentrant fixed provider must reauthenticate the
 * reservation, live identity, exact frozen NC05 no-compiler operation, held
 * originals, observer, trusted time >= its retained last tick and < expiry,
 * current revocation and consumed state at the actual operation, indivisibly
 * with its protected one-shot fence. It may not touch or retain this SQLite
 * connection, defer work, accept a target, retry or infer success from ACKs.
 * TRUE means handoff disposition known only; never evidence of OS terminal.
 * Retire must consume ownership without rearming; on ambiguity retain the
 * outer quarantine. Neither call removes evidence or releases other leases.
 * A failed close leaves a live connection; do not attempt close again.
 */
#include <string.h>
extern BOOL df_nc05_protected_nc05_only_at_use_r1(void);
extern BOOL df_nc05_protected_retire_controller_r1(
    const BYTE ticket[32], BOOL quarantine, BOOL ledger_closed);

static BOOL tail_main_fenced_r1(sqlite3 *db)
{
    return db && !sqlite3_get_autocommit(db) &&
        sqlite3_txn_state(db, "main") == SQLITE_TXN_WRITE &&
        sqlite3_next_stmt(db, NULL) == NULL;
}

/* Re-read #17 on the same guarded connection (no reopen or state change).
 * The exact second tick is internal; do not take the receipt from a caller.
 * This is a consistency guard, not ledger provenance or proof of commit.
 */
static BOOL tail_consumption_matches_r1(void)
{
    static const BYTE domain[] = "NC05.committed.v1";
    static const char sql[] =
        "SELECT id FROM main.nc05 WHERE id=1 AND binding=?1 AND generation=?2"
        " AND revoked=0 AND phase='CONSUMED' AND tick=?3 AND receipt=?4"
        " AND (SELECT count(*) FROM main.nc05)=1";
    BYTE pre[sizeof(domain)-1+32+8], digest[32] = {0};
    static const BYTE zero[32] = {0};
    sqlite3 *db = g.snap.ledger;
    sqlite3_stmt *st = NULL;
    unsigned i;
    int ok;
    if (!tail_main_fenced_r1(db) || g.snap.not_before <= 0 ||
        g.snap.generation <= 0 || g.snap.generation >= INT64_MAX ||
        g.consumed < g.snap.not_before || g.consumed > g.last ||
        g.last >= g.snap.expires || !memcmp(g.ticket,zero,32) ||
        !memcmp(g.snap.binding,zero,32)) return FALSE;
    memcpy(pre, domain, sizeof(domain)-1);
    memcpy(pre+sizeof(domain)-1, g.snap.binding, 32);
    for (i=0;i<8;i++)
        pre[sizeof(pre)-1-i]=(BYTE)((uint64_t)g.consumed>>(8*i));
    if (df_nc05_control_hash_r1(pre,sizeof(pre),digest)!=TRUE ||
        !memcmp(digest,zero,32)) return FALSE;
    ok = sqlite3_prepare_v2(db,sql,-1,&st,NULL)==SQLITE_OK &&
        sqlite3_bind_blob(st,1,g.snap.binding,32,SQLITE_STATIC)==SQLITE_OK &&
        sqlite3_bind_int64(st,2,g.snap.generation)==SQLITE_OK &&
        sqlite3_bind_int64(st,3,g.consumed)==SQLITE_OK &&
        sqlite3_bind_blob(st,4,digest,32,SQLITE_STATIC)==SQLITE_OK &&
        sqlite3_step(st)==SQLITE_ROW && sqlite3_step(st)==SQLITE_DONE;
    return sqlite3_finalize(st)==SQLITE_OK && ok && tail_main_fenced_r1(db);
}

void df_nc05_control_fixed_fixture_only_r1(void)
{
    BOOL known = FALSE;
    if (guard_claim_effect()!=TRUE) return;
    /* Claim spent before any call-out. Never repeat on rejection or loss. */
    if (tail_consumption_matches_r1()==TRUE &&
        df_nc05_protected_nc05_only_at_use_r1()==TRUE &&
        tail_main_fenced_r1(g.snap.ledger)) known = TRUE;
    guard_finish_effect(known);
}

void df_nc05_control_leave_r1(void)
{
    BOOL quarantine = TRUE, closed = FALSE, retired;
    sqlite3 *db;
    if (guard_claim_leave(&quarantine)!=TRUE) return;
    db=g.snap.ledger;
    if (db) {
        if (!sqlite3_get_autocommit(db) ||
            sqlite3_txn_state(db,"main")!=SQLITE_TXN_NONE)
            quarantine=TRUE;
        if (sqlite3_close(db)==SQLITE_OK) {
            closed=TRUE;
            g.snap.ledger=NULL;
        }
    }
    if (closed!=TRUE || quarantine!=FALSE) quarantine=TRUE;
    retired=df_nc05_protected_retire_controller_r1(g.ticket,quarantine,closed);
    guard_finish_leave(closed==TRUE && retired==TRUE && quarantine==FALSE);
}
