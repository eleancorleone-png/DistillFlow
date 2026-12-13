"""Linux isolated offline integration, fixed fake private DB + no OS target.
Run as python3 -B test_nc05_at_use_c.py in this directory. The system C
compiler links SQLite and libcrypto. Test declarations are Linux-only, not
Windows SDK or release dependencies. Never link the fake ports into a product.
"""
from pathlib import Path
import tempfile
import subprocess
import sqlite3
from contextlib import closing
import sys
import nc05_consume as ledger
from test_nc05_consume import setup, ORIGINAL
from hashlib import sha256

WIN = """
#include <stdint.h>
typedef uint8_t BYTE;
typedef uint32_t DWORD;
typedef int BOOL;
typedef struct { uint32_t x,y; } FILETIME, LUID;
#define TRUE 1
#define SECURITY_MAX_SID_SIZE 68
"""

SQL = """
typedef struct sqlite3 sqlite3;
typedef struct sqlite3_stmt sqlite3_stmt;
#define SQLITE_OK 0
#define SQLITE_ROW 100
#define SQLITE_DONE 101
#define SQLITE_STATIC ((void(*)(void*))0)
int sqlite3_exec(sqlite3*,const char*,int(*)(void*,int,char**,char**),void*,char**);
int sqlite3_prepare_v2(sqlite3*,const char*,int,sqlite3_stmt**,const char**);
int sqlite3_step(sqlite3_stmt*);
long long sqlite3_column_int64(sqlite3_stmt*,int);
int sqlite3_finalize(sqlite3_stmt*);
int sqlite3_bind_blob(sqlite3_stmt*,int,const void*,int,void(*)(void*));
int sqlite3_bind_int64(sqlite3_stmt*,int,long long);
int sqlite3_changes(sqlite3*);
int sqlite3_get_autocommit(sqlite3*);
int sqlite3_open_v2(const char*,sqlite3**,int,const char*);
int sqlite3_close(sqlite3*);
"""

TEST = """
#if defined(_WIN32) || !defined(__linux__) || !defined(NC05_OFFLINE_TEST)
#error test-only
#endif
#include "nc05_at_use_r1.h"
#include <openssl/sha.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
static sqlite3 *db;
static int count,checks,mode;
static const BYTE pin[32]={TEST_BINDING};
BOOL df_nc05_control_enter_r1(const struct df_nc05_native_registration_r1 *r,
  const struct df_nc05_native_identity_r1 *i, struct df_nc05_use_session_r1 *s)
{
    if (mode==1 || r->attempt[0]!=1 || i->process_id!=11) return 0;
    if(sqlite3_open_v2("synthetic.sqlite",&db,2,NULL)!=SQLITE_OK) return 0;
    s->ledger=db;
    memcpy(s->binding,pin,32);
    if(mode==2) s->binding[0]^=1;
    s->generation=mode==3 ? 5 : 4;
    s->not_before=10;
    s->expires=20;
    return TRUE;
}
int64_t df_nc05_control_current_r1(const struct df_nc05_use_session_r1 *s)
{
    if(s->ledger!=db || sqlite3_get_autocommit(db)) abort();
    ++checks;
    if (mode==4 && checks==1) return 9;
    if (mode==5 && checks==2) return 0;
    if (mode==6 && checks==3) return 20;
    if (mode==7 && checks==3) return 11;
    if (mode==8 && checks==3) exit(18);
    return 12;
}
BOOL df_nc05_control_hash_r1(const BYTE *p,size_t n,BYTE out[32])
{
    return mode!=9 && SHA256(p,n,out)!=NULL;
}
void df_nc05_control_fixed_fixture_only_r1(void)
{
    sqlite3 *other=NULL;
    if (!db || checks!=3 || sqlite3_get_autocommit(db)) abort();
    if(sqlite3_open_v2("synthetic.sqlite",&other,2,NULL)!=SQLITE_OK) abort();
    /* A competing writer must see SQLITE_BUSY while the effect is guarded. */
    if(sqlite3_exec(other,"BEGIN IMMEDIATE",NULL,NULL,NULL)!=5) abort();
    if(sqlite3_close(other)!=SQLITE_OK) abort();
    ++count;
    if(mode==10) exit(19);
}
void df_nc05_control_leave_r1(void)
{
    if (sqlite3_close(db)!=SQLITE_OK) abort();
    db=NULL;
}
int main(int argc,char **argv)
{
    struct df_nc05_native_registration_r1 r={0};
    struct df_nc05_native_identity_r1 i={0};
    if(argc!=2) return 2;
    mode=atoi(argv[1]);
    r.abi=1; r.attempt[0]=1; i.process_id=11;
    /* Non-credential sentinels for fake linkage; not a valid R1 registration. */
    r.profile[0]=r.schedule[0]=r.release[0]=r.host_epoch[0]=1;
    r.registration[0]=(BYTE)(mode!=16);
    r.prearmed_observer[0]=(BYTE)(mode!=11);
    r.protected_fixture[0]=(BYTE)(mode!=12);
    df_nc05_native_attempt_frozen_fixture_once_r1(&r,&i);
    printf("%d",count);
    return 0;
}
"""


def test_main():
    if not sys.platform.startswith("linux") or not __debug__:
        raise RuntimeError("Linux test only, assertions required")
    with tempfile.TemporaryDirectory() as root:
        root = Path(root)
        home = Path(__file__).resolve().parent
        (root/"windows.h").write_text(WIN)
        (root/"sqlite3.h").write_text(SQL)
        initial = root/"template"
        initial.mkdir()
        _,p = setup(initial)
        assert p.grant_hash == sha256(ORIGINAL).digest()
        key = ",".join(map(str,ledger._binding(p)))
        (root/"test.c").write_text(TEST.replace("TEST_BINDING",key))
        exe = root/"test"
        subprocess.run(["cc","-std=c11","-O2","-Wall","-Wextra","-Werror","-pedantic",
                        "-DNC05_OFFLINE_TEST","-I",str(root),"-I",str(home),
                        str(home/"nc05_at_use_r1.c"),str(root/"test.c"),
                        "-l:libsqlite3.so.0","-lcrypto","-o",str(exe)],check=True,timeout=30)
        for mode in range(17):
            place = root/str(mode)
            place.mkdir()
            s,p = setup(place)
            if mode == 13:
                assert ledger.revoke(s,p)["state"] == "REVOKED_READY"
            if mode == 14:
                assert ledger.consume(s,p,ORIGINAL,lambda:12)["state"]=="CONSUMED_RECORD_ONLY"
            if mode == 15:
                with closing(sqlite3.connect(s.path)) as db:
                    db.execute("UPDATE nc05 SET phase='PENDING'")
                    db.commit()
            def run(code):
                return subprocess.run([str(exe),str(code)],cwd=place,timeout=8,capture_output=True)
            result = run(mode)
            assert result.returncode == {8:18,10:19}.get(mode,0),mode
            assert result.stdout == (b"1" if mode==0 else b"" if mode in (8,10) else b"0"),mode
            expected = ("HOLD_READY_REVOKED" if mode==13 else
                        "HOLD_PENDING" if mode in (5,9,15) else
                        "HOLD_CONSUMED" if mode in (0,6,7,8,10,14) else "HOLD_READY")
            assert ledger.reconcile(s,p)["state"] == expected,mode
            if expected != "HOLD_READY":
                again = run(0)
                assert again.returncode == 0 and again.stdout == b"0",mode
                assert ledger.reconcile(s,p)["state"] == expected,mode
        print("17/17 fixed synthetic modes, writer exclusion and #17 readback; no native qualification")


if __name__ == "__main__":
    test_main()
