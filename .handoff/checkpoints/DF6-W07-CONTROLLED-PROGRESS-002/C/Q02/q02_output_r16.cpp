// Narrow, synchronous, non-activating output adapter. No ETW imports. Only
// ordinary single-owner *test* descriptors from bounded_producer are allowed.
// The budget counts cumulative payload bytes submitted, not final lengths.
// No replenishment, retries, polling, running-session handles or time claims.
#include <cstdint>
#include <new>
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <evntrace.h>
#define API extern "C" __declspec(dllexport)
static_assert(EVENT_TRACE_FILE_MODE_SEQUENTIAL == 1 &&
              EVENT_TRACE_FILE_MODE_CIRCULAR == 2 &&
              EVENT_TRACE_FILE_MODE_APPEND == 4 &&
              EVENT_TRACE_FILE_MODE_NEWFILE == 8 &&
              EVENT_TRACE_FILE_MODE_PREALLOCATE == 32 &&
              EVENT_TRACE_REAL_TIME_MODE == 256 &&
              EVENT_TRACE_BUFFERING_MODE == 1024, "ETW SDK profile");
#else
#include <sys/stat.h>
#include <unistd.h>
#define API extern "C"
#endif
using u64 = std::uint64_t;
using u32 = std::uint32_t;
using fd_t = std::intptr_t;

// Return diagnostic bits only. No caller-supplied 'proof' bit can turn an
// ETW profile into the controlled ordinary-file output route below.
// https://learn.microsoft.com/windows/win32/etw/logging-mode-constants
// https://learn.microsoft.com/windows/win32/api/evntrace/ns-evntrace-event_trace_properties
API u32 q02_live_deficit(u32 mode, u32 size, u32 pool) noexcept {
#ifdef _WIN32
    EVENT_TRACE_PROPERTIES cfg{};
    cfg.LogFileMode = mode; cfg.MaximumFileSize = size; cfg.MaximumBuffers = pool;
#else
    const struct { u32 LogFileMode, MaximumFileSize, MaximumBuffers; } cfg{mode, size, pool};
#endif
    u32 missing = 1;  // always: total output / time / same-generation STOP not proved
    if (cfg.MaximumBuffers) missing |= 2;  // pool, not lifetime throughput
    if (!cfg.MaximumFileSize) missing |= 4;
    if ((cfg.LogFileMode & 1u) && cfg.MaximumFileSize) missing |= 8;  // size-triggered stop
    if (cfg.LogFileMode & (2u | 1024u)) missing |= 16;  // overwrites
    if (cfg.LogFileMode & 8u) missing |= 32;  // rollover
    if (cfg.LogFileMode & (4u | 32u | 256u)) missing |= 64;  // other uncontrolled I/O
    return missing;
}

namespace {
enum Slot : u32 { intent, opened, raw, stop_intent, closed, terminal, peer, done, failed };
struct State {
    u64 remaining;
    u32 extent, position, peer_size;
    bool recovery, no_peer;
    Slot next;
};

// Borrow the caller's own newly-created ordinary file, never a supplied name.
// The owning layer checks object continuity and fsync/close. An error poisons
// this instance even when the amount of the completed write is unknown.
bool exact_write(fd_t descriptor, const void *bytes, u32 n, u32 cursor) noexcept {
#ifdef _WIN32
    HANDLE h = reinterpret_cast<HANDLE>(descriptor);
    BY_HANDLE_FILE_INFORMATION info{};
    LARGE_INTEGER delta{}, pos{};
    if (GetFileType(h) != FILE_TYPE_DISK || !GetFileInformationByHandle(h, &info)
        || (info.dwFileAttributes & (FILE_ATTRIBUTE_DIRECTORY | FILE_ATTRIBUTE_REPARSE_POINT))
        || info.nNumberOfLinks != 1 || info.nFileSizeHigh || info.nFileSizeLow != cursor
        || !SetFilePointerEx(h, delta, &pos, FILE_CURRENT) || pos.QuadPart != cursor) return false;
    DWORD written = 0;
    return WriteFile(h, bytes, n, &written, nullptr) && written == n;
#else
    if (descriptor < 0 || descriptor > INT32_MAX) return false;
    const int fd = static_cast<int>(descriptor);
    struct stat info{};
    if (fstat(fd, &info) || !S_ISREG(info.st_mode) || info.st_nlink != 1
        || info.st_size != cursor || lseek(fd, 0, SEEK_CUR) != cursor) return false;
    return write(fd, bytes, n) == static_cast<ssize_t>(n);
#endif
}
}

// A new capability is for ONE private disposable namespace. The owning
// adapter must claim its one-shot directory even after a crashed invocation.
API void *q02_reserve(u64 budget, u64 extent, u64 peer_size, u32 recovery) noexcept {
    constexpr u64 maximum = 2097152;  // local memory profile, NOT an ETW write ceiling
    if (!extent || extent > maximum || !peer_size || peer_size > maximum + 4096 ||
        recovery > 1) return nullptr;
    // Bounded operands above. Charge opening, stopping, closing AND failure
    // paths before the caller creates any output. No excess grant for a huge cap.
    const u64 prepaid = extent + (recovery ? 173u : 99u) + peer_size;
    if (prepaid > budget) return nullptr;
    return new (std::nothrow) State{prepaid, static_cast<u32>(extent), 0,
                                    static_cast<u32>(peer_size), recovery != 0, false, intent};
}

// Serial only; no callback and no ownership transfer. Slot order, exact
// lengths and remaining bytes are checked BEFORE every synchronous write.
API int q02_emit(void *opaque, fd_t descriptor, u32 name,
                 const unsigned char *bytes, u64 count) noexcept {
    if (!opaque) return 0;
    auto &s = *static_cast<State *>(opaque);
    Slot step = s.next;
    s.next = failed;
    if (!bytes || !count || count > s.remaining || step >= done) return 0;
    // The peer may fail before the first data byte. Close normally but
    // retain the failure: this path can NEVER emit the peer projection.
    if (step == raw && s.position == 0 && name == stop_intent) {
        step = stop_intent;
        s.no_peer = true;
    }
    if (name != step) return 0;
    const u32 at = step == raw ? s.position : 0;
    if (step == raw) {
        if (count > s.extent - at) return 0;
    } else {
        const u32 wanted = step == peer ? s.peer_size :
                           (step == stop_intent && s.recovery ? 41u : 33u);
        if (count != wanted) return 0;
        if (step == terminal && bytes[0] != (s.no_peer ? 'F' : 'T')) return 0;
    }
    s.remaining -= count;
    const auto n = static_cast<u32>(count);
    if (!exact_write(descriptor, bytes, n, at)) return 0;
    if (step == raw) s.position += n;
    if (step == raw && s.position < s.extent) s.next = raw;
    else if (!s.recovery && step == intent) s.next = raw;
    else if (!s.recovery && step == stop_intent) s.next = terminal;
    else if (step == terminal && s.no_peer) s.next = failed;
    else s.next = static_cast<Slot>(static_cast<u32>(step) + 1);
    return 1;
}

API int q02_finish(void *opaque) noexcept {
    auto *s = static_cast<State *>(opaque);
    const bool complete = s && s->next == done && !s->remaining;
    delete s;
    return complete ? 1 : 0;
}
