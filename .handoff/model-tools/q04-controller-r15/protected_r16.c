/* Native provider-side intersection of the independent authority loan with
 * the live SQLite/open/controller objects. Only these additional checks
 * are implemented here. The R15 caller still checks binding, ticket and
 * transport; the mandatory protected final fence remains independent.
 * No SQL, path reopen, acquisition by PID, issuance, release or retry.
 */
#include "protected_r16.h"
#include <string.h>

typedef struct df_nc05_authority_loan_r16 Loan;
struct owner_pin {
    sqlite3 *db;
    sqlite3_file *file;
    sqlite3_vfs *vfs;
    HANDLE process, thread, reference, main_handle;
    FILE_ID_INFO id;
};

static BOOL private_reference(HANDLE h)
{
    DWORD f=0;
    return (ULONG_PTR)h > 0 && (ULONG_PTR)h < (ULONG_PTR)-16 &&
        GetHandleInformation(h, &f) && !(f & HANDLE_FLAG_INHERIT);
}
static BOOL matches_id(const FILE_ID_INFO *a,const FILE_ID_INFO *b)
{
    return a->VolumeSerialNumber==b->VolumeSerialNumber &&
        !memcmp(&a->FileId,&b->FileId,sizeof a->FileId);
}
static BOOL fixed_ledger(HANDLE h,const FILE_ID_INFO *expected)
{
    FILE_ID_INFO id;
    FILE_STANDARD_INFO s;
    FILE_ATTRIBUTE_TAG_INFO t;
    static const FILE_ID_128 zero={0};
    return GetFileType(h)==FILE_TYPE_DISK &&
        GetFileInformationByHandleEx(h,FileStandardInfo,&s,sizeof s) &&
        !s.Directory && !s.DeletePending && s.NumberOfLinks==1 &&
        GetFileInformationByHandleEx(h,FileAttributeTagInfo,&t,sizeof t) &&
        !(t.FileAttributes & (FILE_ATTRIBUTE_REPARSE_POINT|FILE_ATTRIBUTE_DIRECTORY)) &&
        GetFileInformationByHandleEx(h,FileIdInfo,&id,sizeof id) &&
        memcmp(&id.FileId,&zero,sizeof zero) && matches_id(&id,expected);
}
static BOOL observe(const Loan *l,unsigned index,struct owner_pin *p)
{
    sqlite3 *db=l->cut.proof.session.ledger;
    const char *name;
    int idle=index<2; /* R15 enter, initial recheck, then 4 write-guard checks */
    p->process=l->owner_process;
    p->thread=l->owner_thread;
    p->reference=l->main_reference;
    p->id=l->pinned_main;
    p->db=db;
    if (!db || !private_reference(p->process) || !private_reference(p->thread) ||
        !private_reference(p->reference) ||
        !CompareObjectHandles(GetCurrentProcess(),p->process) ||
        !CompareObjectHandles(GetCurrentThread(),p->thread)) return FALSE;
    /* Only the built-in Win32 family of the pin-checked SQLite image.
     * R15 owns the connection. Do not query a transaction or start one
     * by preparing SQL from a callback. Reject open statements or attaches. */
    name=sqlite3_db_name(db,0);
    if (!name || strcmp(name,"main") || sqlite3_db_name(db,2) ||
        sqlite3_db_readonly(db,"main")!=0 || sqlite3_next_stmt(db,NULL) ||
        !!sqlite3_get_autocommit(db)!=idle ||
        sqlite3_txn_state(db,"main")!=(idle ? SQLITE_TXN_NONE : SQLITE_TXN_WRITE) ||
        sqlite3_file_control(db,"main",SQLITE_FCNTL_VFS_POINTER,&p->vfs)!=SQLITE_OK ||
        !p->vfs || !p->vfs->zName ||
        (strcmp(p->vfs->zName,"win32") && strcmp(p->vfs->zName,"win32-longpath")) ||
        sqlite3_vfs_find(p->vfs->zName)!=p->vfs ||
        sqlite3_file_control(db,"main",SQLITE_FCNTL_FILE_POINTER,&p->file)!=SQLITE_OK ||
        !p->file || !p->file->pMethods ||
        sqlite3_file_control(db,"main",SQLITE_FCNTL_WIN32_GET_HANDLE,&p->main_handle)!=SQLITE_OK ||
        !private_reference(p->main_handle) || p->main_handle==p->reference ||
        !CompareObjectHandles(p->main_handle,p->reference)) return FALSE;
    return fixed_ledger(p->main_handle,&p->id) &&
        fixed_ledger(p->reference,&p->id);
}
static BOOL same_open(const struct owner_pin *a,const struct owner_pin *b)
{
    return a->db==b->db && a->file==b->file && a->vfs==b->vfs &&
        a->process==b->process && a->thread==b->thread &&
        a->reference==b->reference && a->main_handle==b->main_handle &&
        matches_id(&a->id,&b->id);
}

/* One dedicated process, one authorized thread. If first authentication
 * succeeded but the OS checks veto the loan, only the provider may reject
 * it. On any refresh veto R15 already owns the loan including its ledger.
 * A spent or uncertain attempt cannot make a fresh acquisition here. */
static volatile LONG claimed,poison;
#if defined(_MSC_VER)
static __declspec(thread) unsigned reads;
static __declspec(thread) BOOL checking;
#else
static _Thread_local unsigned reads;
static _Thread_local BOOL checking;
#endif
static struct owner_pin retained;
BOOL df_nc05_authenticated_held_cut_r15(struct r15_cut *out)
{
    Loan loan={0};
    struct owner_pin observed={0};
    BOOL status;
    if (!out || checking || reads>=6 ||
        (!reads && InterlockedCompareExchange(&claimed,1,0)!=0) ||
        InterlockedCompareExchange(&poison,0,0)) {
        InterlockedExchange(&poison,1);
        return FALSE;
    }
    checking=TRUE;
    status=df_nc05_authority_read_lease_r16(&loan);
    if (status!=TRUE || !observe(&loan,reads,&observed) ||
        (reads && !same_open(&observed,&retained)) ||
        InterlockedCompareExchange(&poison,0,0)) {
        InterlockedExchange(&poison,1);
        if (!reads && status!=FALSE) df_nc05_protected_reject_slot_r1();
        checking=FALSE;
        return FALSE;
    }
    if (!reads) retained=observed;
    ++reads;
    *out=loan.cut;
    checking=FALSE;
    return TRUE;
}
