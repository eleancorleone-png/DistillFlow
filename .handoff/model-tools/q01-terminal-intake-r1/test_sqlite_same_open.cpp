// Temporary databases only. No path input, broker, observer or live claim.
// Compile the pinned amalgamation and (on Windows) 008 into the same image.
#include "sqlite_same_open.hpp"
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>

int seed_terminal(sqlite3*);
int test_reader_owner();
int test_factory(const df::q01::held_main&, sqlite3*);

namespace {
using namespace df::q01;
constexpr auto hold=observation::hold;
#ifdef _WIN32
constexpr auto wanted=observation::win32_object_consistent_only;
constexpr auto name="win32";
#else
constexpr auto wanted=observation::sqlite_only;
constexpr auto name="unix";
#endif
struct connection {
    sqlite3* db=nullptr;
    ~connection(){ if(db) sqlite3_close_v2(db); }
    bool close(){
        if(sqlite3_close(db)!=SQLITE_OK) return false;
        db=nullptr;
        return true;
    }
    bool open(){
        return sqlite3_open_v2("q01-disposable/probe.db",&db,
            SQLITE_OPEN_CREATE|SQLITE_OPEN_READWRITE|SQLITE_OPEN_PRIVATECACHE|
            SQLITE_OPEN_FULLMUTEX,name)==SQLITE_OK;
    }
    bool exec(const char* sql) const {
        return sqlite3_exec(db,sql,nullptr,nullptr,nullptr)==SQLITE_OK;
    }
};
#ifdef _WIN32
struct retained_handle {
    HANDLE value=nullptr;
    ~retained_handle(){ if(value) CloseHandle(value); }
};
#endif
// The earlier fixture setup closes all its connections before this new
// generation. No D2 sample, handle, open pin or prior read crosses opens.
int test_scoped_reader(){
    static read_vfs reader;
    auto* parent=sqlite3_vfs_find(name);
    auto* original_default=sqlite3_vfs_find(nullptr);
    constexpr auto path="q01-disposable/probe.db";
    constexpr std::uint64_t generation=12;
    if(!reader.install(parent,path,generation)) return 51;
    auto* registered=sqlite3_vfs_find(read_vfs::label);
    if(!registered || registered==parent || original_default!=sqlite3_vfs_find(nullptr)) return 52;
    const auto try_open=[](connection& c,const char* target,int mode){
        return sqlite3_open_v2(target,&c.db,mode|SQLITE_OPEN_FULLMUTEX|SQLITE_OPEN_PRIVATECACHE,
                               read_vfs::label);
    };
    const auto rejected=[&](const char* target,int mode){
        connection c;
        return try_open(c,target,mode)==SQLITE_CANTOPEN && c.close();
    };
    if(!rejected("q01-disposable/other.db",SQLITE_OPEN_READONLY) ||
       !rejected(path,SQLITE_OPEN_READWRITE)) return 53;
    connection owner;
    if(try_open(owner,path,SQLITE_OPEN_READONLY)!=SQLITE_OK ||
       !rejected(path,SQLITE_OPEN_READONLY) || reader.uninstall()) return 54;
    sqlite3* db=owner.db;
    sqlite3_file* file=nullptr;
    if(sqlite3_db_readonly(db,"main")!=1 ||
       sqlite3_file_control(db,"main",SQLITE_FCNTL_FILE_POINTER,&file)!=SQLITE_OK || !file ||
       sqlite3_exec(db,"UPDATE main.probe SET tag=0",nullptr,nullptr,nullptr)!=SQLITE_READONLY ||
       !owner.exec("PRAGMA temp_store=MEMORY;"
                   "CREATE TEMP TABLE terminal_fixture AS SELECT * FROM main.terminal_fixture WHERE id=1;"
                   "BEGIN; SELECT tag FROM main.probe;")) return 55;
    held_main pin{};
    pin.connection=db; pin.named_vfs=registered; pin.main_file=file;
    pin.open_generation=generation; pin.owner=std::this_thread::get_id();
    pin.scope=&reader; pin.read_epoch=reader.read_epoch();
#ifdef _WIN32
    HANDLE raw=nullptr;
    retained_handle retained;
    const auto process=GetCurrentProcess();
    if(sqlite3_file_control(db,"main",SQLITE_FCNTL_WIN32_GET_HANDLE,&raw)!=SQLITE_OK ||
       !DuplicateHandle(process,raw,process,&retained.value,FILE_READ_ATTRIBUTES,FALSE,0) ||
       !GetFileInformationByHandleEx(retained.value,FileIdInfo,&pin.expected,sizeof(pin.expected)))
        return 56;
    pin.retained=retained.value;
#endif
    if(!pin.read_epoch || observe_held_main(pin,db,generation)!=wanted) return 57;
    auto bad=pin;
    bad.scope=nullptr;
    bad.read_epoch=0;
    if(observe_held_main(bad,db,generation)!=hold) return 58;
    bad=pin; ++bad.open_generation;
    if(observe_held_main(bad,db,bad.open_generation)!=hold) return 59;
    const int lifecycle=test_factory(pin,nullptr);
    if(lifecycle) return lifecycle;
    // Same live VFS, open and DB object, but a different SHARED lock cut.
    if(observe_held_main(pin,db,generation)!=wanted ||
       !owner.exec("ROLLBACK; BEGIN; SELECT tag FROM main.probe;") ||
       reader.read_epoch()<=pin.read_epoch ||
       observe_held_main(pin,db,generation)!=hold) return 60;
    pin.read_epoch=reader.read_epoch();
    if(observe_held_main(pin,db,generation)!=wanted || !owner.exec("ROLLBACK") ||
       reader.read_epoch()!=0 || !owner.close() || !reader.fixture_closed()) return 61;
#ifdef _WIN32
    const auto duplicate=retained.value;
    retained.value=nullptr;
    if(!CloseHandle(duplicate)) return 62;
#endif
    if(!rejected(path,SQLITE_OPEN_READONLY) || !reader.uninstall() ||
       sqlite3_vfs_find(read_vfs::label) || sqlite3_vfs_find(nullptr)!=original_default) return 63;
    return 0;
}

// Independent disposable negative controls. A rollback-mode DB with
// a visible journal and a checkpointed WAL-mode DB without any WAL file
// must both fail before a qualifying snapshot can be produced.
int test_storage_refusals(){
    constexpr auto journal_db="q01-disposable/journal.db";
    constexpr auto wal_db="q01-disposable/wal.db";
    if(!std::filesystem::copy_file("q01-disposable/probe.db",journal_db)) return 64;
    {
        std::ofstream marker("q01-disposable/journal.db-journal",std::ios::binary);
        marker.put('J');
        marker.close();
        if(!marker) return 65;
        connection writer;
        if(sqlite3_open_v2(wal_db,&writer.db,SQLITE_OPEN_READWRITE|SQLITE_OPEN_CREATE,name)!=SQLITE_OK ||
           !writer.exec("PRAGMA journal_mode=WAL; CREATE TABLE probe(tag INTEGER);"
                        "INSERT INTO probe VALUES(17);") || !writer.close() ||
           std::filesystem::exists("q01-disposable/wal.db-wal")) return 66;
    }
    const auto refuses=[](read_vfs& scope,const char* target,int expected){
        if(!scope.install(sqlite3_vfs_find(name),target,13)) return false;
        connection reader;
        if(sqlite3_open_v2(target,&reader.db,SQLITE_OPEN_READONLY|SQLITE_OPEN_FULLMUTEX,
                           read_vfs::label)!=SQLITE_OK ||
           reader.exec("BEGIN; SELECT tag FROM main.probe;") ||
           sqlite3_extended_errcode(reader.db)!=expected || scope.read_epoch()!=0) return false;
        return reader.close() && scope.uninstall();
    };
    static read_vfs pending_journal, unsupported_wal;
    if(!refuses(pending_journal,journal_db,SQLITE_IOERR_ACCESS)) return 67;
    if(!refuses(unsupported_wal,wal_db,SQLITE_IOERR_LOCK)) return 68;
    return 0;
}

int test(){
    if(sqlite3_libversion_number()!=3050004 || sqlite3_threadsafe()!=1 ||
       !std::filesystem::create_directory("q01-disposable")) return 1;
    const auto* vfs=sqlite3_vfs_find(name);
    connection owner,peer;
    if(!vfs || !owner.open() || !owner.exec(
        "CREATE TABLE probe(tag INTEGER NOT NULL);INSERT INTO probe VALUES(17);") ||
        !peer.open()) return 2;
    sqlite3* db=owner.db;
    if(seed_terminal(db)) return 34;
    sqlite3_file *file=nullptr,*other=nullptr;
    if(sqlite3_file_control(db,"main",SQLITE_FCNTL_FILE_POINTER,&file)!=SQLITE_OK ||
       sqlite3_file_control(peer.db,"main",SQLITE_FCNTL_FILE_POINTER,&other)!=SQLITE_OK ||
       !file || !other || file==other) return 3;
    constexpr std::uint64_t generation=11;
    held_main pin{};
    pin.connection=db; pin.named_vfs=vfs; pin.main_file=file;
    pin.open_generation=generation; pin.owner=std::this_thread::get_id();
#ifdef _WIN32
    // Fixture provenance only. Retain a separate metadata handle; leave
    // both SQLite-owned handles alone. A second open has the same ID, but
    // not the same kernel object. It must NOT pass the actual 008 check.
    HANDLE raw=nullptr, reopened=nullptr;
    retained_handle retained;
    FILE_ID_INFO peer_id{};
    const auto process=GetCurrentProcess();
    if(sqlite3_file_control(db,"main",SQLITE_FCNTL_WIN32_GET_HANDLE,&raw)!=SQLITE_OK ||
       sqlite3_file_control(peer.db,"main",SQLITE_FCNTL_WIN32_GET_HANDLE,&reopened)!=SQLITE_OK ||
       !DuplicateHandle(process,raw,process,&retained.value,FILE_READ_ATTRIBUTES,FALSE,0) ||
       !GetFileInformationByHandleEx(retained.value,FileIdInfo,&pin.expected,sizeof(pin.expected)) ||
       !GetFileInformationByHandleEx(reopened,FileIdInfo,&peer_id,sizeof(peer_id)) ||
       pin.expected.VolumeSerialNumber!=peer_id.VolumeSerialNumber ||
       std::memcmp(&pin.expected.FileId,&peer_id.FileId,sizeof(peer_id.FileId))!=0) return 4;
    pin.retained=retained.value;
#endif
    if(observe_held_main(pin,db,generation)!=hold || !owner.exec("BEGIN") ||
       observe_held_main(pin,db,generation)!=hold ||
       !owner.exec("SELECT tag FROM main.probe") ||
       observe_held_main(pin,db,generation)!=wanted) return 5;

    auto bad=pin;
    sqlite3_vfs copy=*vfs;
    bad.named_vfs=&copy;
    if(observe_held_main(bad,db,generation)!=hold) return 6;
    bad=pin; bad.main_file=other;
    if(observe_held_main(bad,db,generation)!=hold ||
       observe_held_main(pin,db,generation+1)!=hold ||
       observe_held_main(pin,peer.db,generation)!=hold) return 7;
    observation moved=wanted;
    std::thread worker([&]{ moved=observe_held_main(pin,db,generation); });
    worker.join();
    if(moved!=hold) return 8;
#ifdef _WIN32
    bad=pin; bad.retained=raw;
    if(observe_held_main(bad,db,generation)!=hold) return 9;
    bad=pin; bad.retained=reopened;
    if(observe_held_main(bad,db,generation)!=hold) return 10;
    bad=pin; bad.expected.FileId.Identifier[0]^=1;
    if(observe_held_main(bad,db,generation)!=hold) return 11;
#endif
    // Prove the bound SQLite connection remains usable after all checks.
    sqlite3_stmt* stmt=nullptr;
    if(sqlite3_prepare_v2(db,"SELECT tag FROM main.probe",-1,&stmt,nullptr)!=SQLITE_OK) return 12;
    const bool ok=sqlite3_stmt_readonly(stmt) && sqlite3_db_handle(stmt)==db &&
        observe_held_main(pin,db,generation)==wanted &&
        sqlite3_step(stmt)==SQLITE_ROW && sqlite3_column_int(stmt,0)==17 &&
        sqlite3_step(stmt)==SQLITE_DONE && observe_held_main(pin,db,generation)==wanted;
    if(sqlite3_finalize(stmt)!=SQLITE_OK || !ok) return 13;
    const int lifecycle=test_factory(pin,peer.db);
    if(lifecycle) return lifecycle;
    if(!owner.exec("ROLLBACK") || observe_held_main(pin,db,generation)!=hold) return 14;
    if(!peer.close() || !owner.close()) return 15;
#ifdef _WIN32
    // Never close either SQLite-owned handle. Close our sole duplicate once.
    const auto duplicate=retained.value;
    retained.value=nullptr;
    if(!CloseHandle(duplicate)) return 18;
#endif
    return 0;
}
}
int main(int argc,char**){
    if(argc!=1) return 16;
    try{
        const int rc=test();
        if(rc) return rc;
        const int scoped=test_scoped_reader();
        if(scoped) return scoped;
        const int denied=test_storage_refusals();
        if(denied) return denied;
        const int caller=test_reader_owner();
        if(caller) return caller;
#ifdef _WIN32
        std::puts("SQLITE_WIN32_008_HELD_OBJECT_ONLY");
#else
        std::puts("SQLITE_UNIX_TRANSACTION_ONLY");
#endif
        std::puts("Q01_R7_FACTORY_CANDIDATE_OBSERVATION_ONLY");
        std::puts("Q01_R8_D2_SQLITE_TERMINAL_PROJECTION_ONLY");
        std::puts("Q01_R9_REGISTERED_READER_D2_ONLY");
        std::puts("Q01_R10_OWNER_LOCAL_DISPOSAL_ONLY");
        std::puts("Q01_R11_FINAL_WINDOW_LOCAL_ONLY");
        std::puts("Q01_R12_BOUND_SELECTION_LOCAL_ONLY");
        std::puts("Q01_R13_SELECTED_CLOSURE_LOCAL_ONLY");
        return 0;
    }catch(...){return 17;}
}
