#if defined(_WIN32) || !defined(__linux__) || !defined(NC05_OFFLINE_TEST)
#error isolated linux test only
#endif
#ifndef NC05_SQLITE_TEST_DECLS
#define NC05_SQLITE_TEST_DECLS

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

#define SQLITE_TXN_NONE 0
#define SQLITE_TXN_WRITE 2
sqlite3_stmt *sqlite3_next_stmt(sqlite3 *,sqlite3_stmt *);
int sqlite3_txn_state(sqlite3 *,const char *);
#endif
