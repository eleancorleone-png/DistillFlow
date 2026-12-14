#ifndef DF_Q03_RT_PASSIVE_008_H
#define DF_Q03_RT_PASSIVE_008_H
#include <windows.h>
#include <evntrace.h>
#include <evntcons.h>

// One zero-initialized context per reader. Bind before opening a separately
// authorized reader, keep context, name and log alive until that worker joins,
// and inspect counters only after join. No multi-writer access or rebind.
// Session/generation are caller-provided correlation labels, not proof of
// authority, STOP, natural drain, loss, or protected terminal readback.
struct df_q03_rt_passive_context_008 {
  GUID provider{};
  GUID session{};
  ULONGLONG generation{};
  USHORT event_id{};
  UCHAR event_version{};
  bool bound{}, overflow{};
  ULONGLONG matched_events{}, other_events{}, buffer_callbacks{};
};

extern "C" void WINAPI df_q03_rt_on_record_008(PEVENT_RECORD r) noexcept;
extern "C" ULONG WINAPI df_q03_rt_on_buffer_008(PEVENT_TRACE_LOGFILEW l) noexcept;
extern "C" BOOL df_q03_rt_configure_callbacks_008(
    df_q03_rt_passive_context_008* s, EVENT_TRACE_LOGFILEW* log,
    wchar_t* logger_name, const GUID* provider, const GUID* session,
    ULONGLONG generation, USHORT id, UCHAR version) noexcept;
#endif
