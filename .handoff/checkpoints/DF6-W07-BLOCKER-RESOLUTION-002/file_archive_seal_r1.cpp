#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define _WIN32_WINNT 0x0A00
#include "file_archive_internal_r1.h"

extern "C" df_w07_file_archive::result df_file_archive_seal_r1(
    HANDLE writer, const df_w07_file_archive::pin* expected, const BYTE* raw) noexcept {
    using namespace df_w07_file_archive;
    if (!expected || !raw) return result::refused;
    const pin p=*expected;
    if (!pin_valid(p) || !hash_matches(raw,p) || !same_object(writer,p,0) || !at(writer,0))
        return result::refused;
    DWORD written{};
    // After the first write, any failure is an uncertain original attempt.
    // No per-path fallback, overwrite, truncate, or automatic retry.
    if (!WriteFile(writer,raw,p.byte_count,&written,nullptr) || written!=p.byte_count ||
        !FlushFileBuffers(writer) || !same_object(writer,p,p.byte_count) ||
        !at(writer,p.byte_count)) return result::commit_unknown;
    return result::flushed_not_published; // Require separate, bound readback.
}
