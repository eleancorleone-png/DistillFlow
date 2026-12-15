#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include "q03_rt_passive_008.h"

static void bump(ULONGLONG& n, bool& overflow) noexcept {
  if (n == ~ULONGLONG{0}) { overflow = true; return; }
  ++n;
}

extern "C" void WINAPI df_q03_rt_on_record_008(PEVENT_RECORD r) noexcept {
  if (!r || !r->UserContext) return;
  auto& s = *static_cast<df_q03_rt_passive_context_008*>(r->UserContext);
  if (!s.bound) return;
  const auto& h = r->EventHeader;
  if (IsEqualGUID(h.ProviderId, s.provider) &&
      h.EventDescriptor.Id == s.event_id &&
      h.EventDescriptor.Version == s.event_version)
    bump(s.matched_events, s.overflow);
  else
    bump(s.other_events, s.overflow);
}

extern "C" ULONG WINAPI df_q03_rt_on_buffer_008(PEVENT_TRACE_LOGFILEW l) noexcept {
  if (l && l->Context) {
    auto& s = *static_cast<df_q03_rt_passive_context_008*>(l->Context);
    if (s.bound) bump(s.buffer_callbacks, s.overflow);
  }
  return TRUE; // Never terminate processing or signal a purported drain.
}

extern "C" BOOL df_q03_rt_configure_callbacks_008(
    df_q03_rt_passive_context_008* s, EVENT_TRACE_LOGFILEW* log,
    wchar_t* logger_name, const GUID* provider, const GUID* session,
    ULONGLONG generation, USHORT id, UCHAR version) noexcept {
  const GUID zero{};
  if (!s || s->bound || !log || !logger_name || !*logger_name || !provider ||
      !session || !generation || IsEqualGUID(*provider, zero) ||
      IsEqualGUID(*session, zero)) return FALSE;
  const GUID p = *provider, g = *session;
  EVENT_TRACE_LOGFILEW c{};
  c.LoggerName = logger_name;
  c.ProcessTraceMode = PROCESS_TRACE_MODE_REAL_TIME | PROCESS_TRACE_MODE_EVENT_RECORD;
  c.Context = s;
  c.EventRecordCallback = df_q03_rt_on_record_008;
  c.BufferCallback = df_q03_rt_on_buffer_008;
  *s = {};
  s->provider = p; s->session = g; s->generation = generation;
  s->event_id = id; s->event_version = version; s->bound = true;
  *log = c;
  return TRUE;
}
