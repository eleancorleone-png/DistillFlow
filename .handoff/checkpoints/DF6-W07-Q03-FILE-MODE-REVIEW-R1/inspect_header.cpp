#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define _WIN32_WINNT 0x0A00
#include <windows.h>
#include <evntrace.h>
#include <evntcons.h>
#include <cstdio>

int wmain(int argc, wchar_t** argv) {
    if (argc != 2) return 2;
    // File only. Intentionally no LoggerName, StartTrace, ControlTrace,
    // callbacks or ProcessTrace: inspect the header populated by Windows.
    EVENT_TRACE_LOGFILEW log{};
    log.LogFileName = argv[1];
    const TRACEHANDLE reader = OpenTraceW(&log);
    if (reader == INVALID_PROCESSTRACE_HANDLE) {
        std::printf("open_read_only_win32=%lu\n", GetLastError());
        return 3;
    }
    const auto& h = log.LogfileHeader;
    std::printf("header_mode=0x%08lX pointer_size=%lu buffers_written=%lu header_events_lost=%lu header_buffers_lost=%lu\n",
                h.LogFileMode, h.PointerSize, h.BuffersWritten, h.EventsLost, h.BuffersLost);
    const ULONG closed=CloseTrace(reader);
    std::printf("close_status=%lu started_session=false process_trace_called=false\n", closed);
    return closed==ERROR_SUCCESS ? 0 : 4;
}