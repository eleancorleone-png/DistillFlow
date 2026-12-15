/* Isolated adapter test. No channel, credentials, NC05 data or operations.
 * Controller and authority symbols must all be private test names. */
#if !defined(DF_R16_PROOF_TEST) || !defined(df_nc05_authority_read_lease_r16) || \
    !defined(df_nc05_protected_reject_slot_r1) || !defined(df_nc05_authenticated_held_cut_r15) || defined(NDEBUG)
#error test-only renames required
#endif
#include "protected_r16.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static struct df_nc05_authority_loan_r16 fixture;
static HANDLE actual,other;
static sqlite3 *second;
static int mode,calls,rejects;
static HANDLE borrow(HANDLE h,DWORD mask,BOOL inherit)
{
    HANDLE copy=NULL;
    assert(DuplicateHandle(GetCurrentProcess(),h,GetCurrentProcess(),&copy,mask,inherit,0));
    return copy;
}
BOOL df_nc05_authority_read_lease_r16(struct df_nc05_authority_loan_r16 *l)
{
    ++calls;
    *l=fixture;
    l->cut.tick=calls;
    switch (mode) {
    case 1: return FALSE;
    case 2: l->owner_thread=l->owner_process;break;
    case 3: l->owner_process=l->owner_thread;break;
    case 5: l->main_reference=actual;break;
    case 6: l->main_reference=other;break;
    case 7: l->pinned_main.FileId.Identifier[0]^=1;break;
    case 8: l->pinned_main.VolumeSerialNumber^=1;break;
    case 12: if (calls==4) return FALSE;break;
    case 13: if (calls==2) l->main_reference=other;break;
    case 15: if (calls==2) l->cut.proof.session.ledger=second;break;
    }
    return TRUE;
}
void df_nc05_protected_reject_slot_r1(void) { ++rejects; }
static void sql(sqlite3 *db,const char *s)
{
    assert(sqlite3_exec(db,s,NULL,NULL,NULL)==SQLITE_OK);
}
int main(int argc,char **argv)
{
    sqlite3 *db=NULL;
    sqlite3_stmt *st=NULL;
    struct r15_cut out={0};
    int stop,i,seen;
    assert(argc==2);
    mode=atoi(argv[1]);
    assert(mode>=0 && mode<16);
    assert(GetFileAttributesW(L"isolated.db")==INVALID_FILE_ATTRIBUTES &&
           GetLastError()==ERROR_FILE_NOT_FOUND);
    assert(sqlite3_open_v2("isolated.db",&db,SQLITE_OPEN_CREATE|SQLITE_OPEN_READWRITE,"win32")==SQLITE_OK);
    sql(db,"CREATE TABLE ordinary(n INTEGER)");
    fixture.cut.proof.session.ledger=db;
    assert(sqlite3_file_control(db,"main",SQLITE_FCNTL_WIN32_GET_HANDLE,&actual)==SQLITE_OK);
    assert(GetFileInformationByHandleEx(actual,FileIdInfo,&fixture.pinned_main,sizeof fixture.pinned_main));
    fixture.owner_process=borrow(GetCurrentProcess(),SYNCHRONIZE,FALSE);
    fixture.owner_thread=borrow(GetCurrentThread(),SYNCHRONIZE,FALSE);
    fixture.main_reference=borrow(actual,FILE_READ_ATTRIBUTES,mode==4);
    if (mode==6) {
        FILE_ID_INFO same;
        other=CreateFileW(L"isolated.db",FILE_READ_ATTRIBUTES,FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,
                          NULL,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,NULL);
        assert(other!=INVALID_HANDLE_VALUE);
        assert(GetFileInformationByHandleEx(other,FileIdInfo,&same,sizeof same));
        assert(!memcmp(&same,&fixture.pinned_main,sizeof same));
    }
    if (mode==9) assert(sqlite3_prepare_v2(db,"SELECT 1",-1,&st,NULL)==SQLITE_OK);
    if (mode==10) sql(db,"ATTACH DATABASE ':memory:' AS extra");
    if (mode==11) sql(db,"BEGIN IMMEDIATE");
    if (mode==13) other=borrow(actual,FILE_READ_ATTRIBUTES,FALSE);
    if (mode==15) assert(sqlite3_open_v2("isolated.db",&second,SQLITE_OPEN_READWRITE,"win32")==SQLITE_OK);
    stop=mode==0?7:mode==12?4:mode==14?3:mode>=13?2:1;
    for (i=1;i<=6 && i<=stop;++i) {
        if (i==3 && mode!=14) sql(db,"BEGIN IMMEDIATE");
        if (i==4 || i==5) sql(db,"COMMIT; BEGIN IMMEDIATE");
        memset(&out,0,sizeof out);
        if (i==stop) {
            assert(df_nc05_authenticated_held_cut_r15(&out)==FALSE);
            assert(!out.proof.session.ledger && !out.tick);
        } else {
            assert(df_nc05_authenticated_held_cut_r15(&out)==TRUE);
            assert(out.proof.session.ledger==db && out.tick==i);
        }
    }
    assert(calls==(stop==7?6:stop));
    seen=calls;
    assert(df_nc05_authenticated_held_cut_r15(&out)==FALSE && calls==seen);
    assert(rejects==(mode>=2 && mode<=11));
    if (st) assert(sqlite3_finalize(st)==SQLITE_OK);
    if (!sqlite3_get_autocommit(db)) sql(db,"ROLLBACK");
    if (other) assert(CloseHandle(other));
    assert(CloseHandle(fixture.main_reference));
    assert(CloseHandle(fixture.owner_thread));
    assert(CloseHandle(fixture.owner_process));
    if (second) assert(sqlite3_close(second)==SQLITE_OK);
    assert(sqlite3_close(db)==SQLITE_OK);
    assert(DeleteFileW(L"isolated.db"));
    puts("R16_PROTECTED_HOLD");
    return 0;
}
