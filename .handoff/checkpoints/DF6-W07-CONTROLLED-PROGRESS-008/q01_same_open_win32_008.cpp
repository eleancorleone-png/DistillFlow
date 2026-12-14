#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define _WIN32_WINNT 0x0A00
#include <windows.h>
#include <sqlite3.h>
#include <cstring>

// Optional identity primitive, not a VFS, guard, authority, or D2 replacement.
// Compile/link only into the SQLite-owning module, never a second SQLite copy
// against a foreign sqlite3*. The q15 owner must hold the same-open lock and
// retain both objects; expected must come from its separately approved pin.
// This does not reopen a path, read data, close a borrowed handle, authorize,
// qualify the VFS, or establish sole ownership of journal/WAL or storage.
extern "C" int df_q01_same_open_win32_008(
    sqlite3* db, const sqlite3_vfs* approved_vfs, HANDLE retained,
    const FILE_ID_INFO* expected) noexcept {
    const FILE_ID_128 zero{};
    if (!db || !approved_vfs || !expected || !retained ||
        retained == INVALID_HANDLE_VALUE || expected->VolumeSerialNumber == 0 ||
        std::memcmp(&expected->FileId, &zero, sizeof(zero)) == 0) return 0;
    sqlite3_vfs* actual_vfs = nullptr;
    if (sqlite3_file_control(db, "main", SQLITE_FCNTL_VFS_POINTER, &actual_vfs) !=
        SQLITE_OK || actual_vfs != approved_vfs) return 0;
    HANDLE via_sqlite = INVALID_HANDLE_VALUE;
    if (sqlite3_file_control(db, "main", SQLITE_FCNTL_WIN32_GET_HANDLE, &via_sqlite) !=
        SQLITE_OK || !via_sqlite || via_sqlite == INVALID_HANDLE_VALUE ||
        GetFileType(via_sqlite) != FILE_TYPE_DISK ||
        GetFileType(retained) != FILE_TYPE_DISK ||
        !CompareObjectHandles(via_sqlite, retained)) return 0;
    FILE_ID_INFO a{}, b{};
    if (!GetFileInformationByHandleEx(via_sqlite, FileIdInfo, &a, sizeof(a)) ||
        !GetFileInformationByHandleEx(retained, FileIdInfo, &b, sizeof(b))) return 0;
    const auto same = [expected](const FILE_ID_INFO& v) noexcept {
        return v.VolumeSerialNumber == expected->VolumeSerialNumber &&
            std::memcmp(&v.FileId, &expected->FileId, sizeof(v.FileId)) == 0;
    };
    return same(a) && same(b);
}
