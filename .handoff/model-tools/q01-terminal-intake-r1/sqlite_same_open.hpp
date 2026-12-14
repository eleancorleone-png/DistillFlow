#pragma once
// For the SQLite-owning TU only. A candidate check inside the owner's
// sealed::read_current bracket, not an implementation of sealed::read_current.
// The owner retains its lock, DB, VFS, generation and original handle pins
// across both calls. Never accept an untrusted sqlite3* or deserialize these.
// No path lookup, opens, changes, dispatch, receipt, or proof of authority.
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define _WIN32_WINNT 0x0A00
#include <windows.h>
#endif
#include <sqlite3.h>
#include <cstdint>
#include <thread>
#include "q01_read_vfs.hpp"

#ifdef _WIN32
extern "C" int df_q01_same_open_win32_008(
    sqlite3*, const sqlite3_vfs*, HANDLE, const FILE_ID_INFO*) noexcept;
#endif

namespace df::q01 {
enum class observation { hold, sqlite_only, win32_object_consistent_only };

struct held_main {
    sqlite3* connection;
    const sqlite3_vfs* named_vfs;
    const sqlite3_file* main_file;
    std::uint64_t open_generation;
    std::thread::id owner;
#ifdef _WIN32
    HANDLE retained;  // independent handle value, same open file object
    FILE_ID_INFO expected;
#endif
    const read_vfs* scope=nullptr;
    std::uint64_t read_epoch=0;
};

// Only an explicit, already active main transaction. A path, a database
// pointer, and an in-process SQLite check alone never prove Win32 identity.
// Owner is responsible for fence freshness, identity provenance, clock,
// journal/sidecars, transaction continuity and independent terminal evidence.
[[nodiscard]] inline observation observe_held_main(
        const held_main& pin, sqlite3* db, std::uint64_t current_generation) noexcept {
    constexpr auto hold=observation::hold;
    if (!db || pin.connection!=db || pin.owner!=std::this_thread::get_id() ||
        !current_generation || pin.open_generation!=current_generation ||
        !pin.named_vfs || !pin.main_file || sqlite3_get_autocommit(db)) return hold;
    const int txn=sqlite3_txn_state(db,"main");
    if (txn!=SQLITE_TXN_READ && txn!=SQLITE_TXN_WRITE) return hold;
    sqlite3_vfs* vfs=nullptr;
    sqlite3_file* file=nullptr;
    if (sqlite3_file_control(db,"main",SQLITE_FCNTL_VFS_POINTER,&vfs)!=SQLITE_OK ||
        vfs!=pin.named_vfs ||
        sqlite3_file_control(db,"main",SQLITE_FCNTL_FILE_POINTER,&file)!=SQLITE_OK ||
        file!=pin.main_file || !file->pMethods || !vfs->zName) return hold;
    // Never treat the dedicated reader as the legacy native VFS. Recheck
    // its own generation and live SHARED-lock epoch on *every* observation.
    if (pin.scope) {
        if (!pin.scope->observes(vfs,file,current_generation,pin.read_epoch) ||
            txn!=SQLITE_TXN_READ || sqlite3_db_readonly(db,"main")!=1) return hold;
    } else if (pin.read_epoch || std::strcmp(vfs->zName,read_vfs::label)==0) return hold;
#ifdef _WIN32
    HANDLE borrowed=INVALID_HANDLE_VALUE;
    if (sqlite3_file_control(db,"main",SQLITE_FCNTL_WIN32_GET_HANDLE,&borrowed)!=SQLITE_OK ||
        borrowed==pin.retained ||
        df_q01_same_open_win32_008(db,vfs,pin.retained,&pin.expected)!=1) return hold;
    return observation::win32_object_consistent_only;
#else
    return observation::sqlite_only;
#endif
}
} // namespace df::q01
