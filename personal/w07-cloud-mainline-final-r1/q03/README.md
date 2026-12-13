# Q03 FILE / RT: diagnostic only

Use `python -B test_q03_counter_triage.py` for the isolated projection tests.
The diagnostic reads one bounded JSON object on stdin, does not open an ETW
session, and returns HOLD even for a structurally consistent positive or zero
projection. Never use a zero exit code as execution eligibility.

The real hosted [FILE run](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49155635471)
and [RT run](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49156248948)
each reported 0→0 for its own loss counter. This is not proof of coverage
or proof of no loss; RT's strict raw profile did not match. The new diagnostic
distinguishes a reported delta from a failed observation. See Microsoft's
[EVENT_TRACE_PROPERTIES](https://learn.microsoft.com/windows/win32/api/evntrace/ns-evntrace-event_trace_properties)
for the distinct counters; the exact modes are W07-specific, not general ETW rules.

No positive load ran. The separate RT-only zero-input disambiguation is recorded in the top-level evidence. Before any future positive run, obtain
explicit experimental scope for one lane, one session and one STOP, use
an exclusive ETW resource slot and bounded termination, and preserve original
controller and corroborating readback. FILE requires same held ETL across STOP
and sealed independent readback; RT requires the correct generation, original
callback, natural drain and an independently verified final counter. Do not
substitute EventsLost, queue overflow, a projected increment or synthetic input
for either lane's positive evidence. Missing provenance or STOP uncertainty is
HOLD; never retry an unknown STOP for the same attempt.
