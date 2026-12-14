#ifndef DF_W07_FILE_ARCHIVE_HANDLE_R1_H
#define DF_W07_FILE_ARCHIVE_HANDLE_R1_H
#include <windows.h>
#include <array>
#include <cstdint>

namespace df_w07_file_archive {
using digest = std::array<BYTE,32>;
struct pin {
    FILE_ID_INFO object{};
    DWORD byte_count{};
    digest sha256{};
};
enum class result : std::uint32_t { refused, commit_unknown, flushed_not_published,
                                    readback_mismatch, readback_matches };
// Only bound, separately held, non-inheritable synchronous handles with a
// dedicated cursor at zero are eligible. No pathname lookup, truncation or
// authority is supplied here. Keeper supplies a fresh exclusive writer;
// the independent reader gets its own authorized read-only handle to the
// pinned sealed object after the writer has closed. Neither side closes the
// borrowed handle. Preserve the original raw bytes; use existing E2 on
// separately verified controller/observer snapshots, never on this status.
}
extern "C" df_w07_file_archive::result df_file_archive_seal_r1(
    HANDLE writer, const df_w07_file_archive::pin* expected, const BYTE* raw) noexcept;
extern "C" df_w07_file_archive::result df_file_archive_readback_r1(
    HANDLE reader, const df_w07_file_archive::pin* expected, BYTE* out, DWORD capacity) noexcept;
#endif
