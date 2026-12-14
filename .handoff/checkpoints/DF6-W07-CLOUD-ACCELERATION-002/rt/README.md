# Q03 RT passive callback projection
Run from the pinned dev-handoff tree:

```text
node .handoff/checkpoints/DF6-W07-CLOUD-ACCELERATION-002/rt/test-passive-snapshot.cjs
```

This offline adapter calls the pre-existing readiness, interlock, joined drain and terminal composition. Only after they agree does it compare the independently supplied **fixture** role mappings and worker-joined snapshots to each role's journal. The Win32 context's `matched_events`, `buffer_callbacks` and `other_events` are transported as canonical unsigned 64-bit decimal strings, not binary floating-point. Only completed matched callbacks and continued buffers are compared; other events are not counted as lost. Overflow, missing snapshots, wrong scope, mismatched marker context or different mappings, and reads outside the joined window stop projection.

An upstream adapter must separately authenticate the mapping from the logical scope to the real reader, session GUID, generation, provider, event ID and version. `WORKER_JOINED`, fixture times, and cross-role comparisons do not authenticate that adapter or actually join native workers. The passive callbacks themselves are not a native Controller. Neither natural drain nor independently protected terminal evidence has been verified on Windows here. An RT loss conclusion uses the original STOP `RealTimeBuffersLost` against its admitted baseline, never callback totals or FILE loss. See Microsoft's [ProcessTrace](https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nf-evntrace-processtrace) and [EVENT_TRACE_PROPERTIES](https://learn.microsoft.com/en-us/windows/win32/api/evntrace/ns-evntrace-event_trace_properties).

## Native callback payload (R3)

After the observer has actually joined the worker, `encode_joined_context` in `passive-native-frame.h` copies the existing `df_q03_rt_passive_context_008` into canonical JSON. It serializes GUID fields explicitly and preserves 64-bit generation and counters as decimal strings. The role, exact stream, marker, joined state and sample tick must come from the existing independently bound observer, not from the emitted payload. `attachFrame` joins those inputs into the shape consumed by `comparePassiveSnapshots`; it does not infer a join or authorize an effect. It rejects extra, duplicate, noncanonical and out-of-range fields. The same payload is never a STOP or native proof.

The ordinary Node test uses a pinned literal fixture. For a local cross-language synthetic check, compile `test-passive-export.cxx` in C++17 mode and pass its stdout into `node test-passive-snapshot.cjs --compiled-frame`. For example on Linux:

```sh
g++ -std=c++17 -Wall -Wextra -Werror -pedantic test-passive-export.cxx -o /tmp/df-rt-frame-test
/tmp/df-rt-frame-test | node test-passive-snapshot.cjs --compiled-frame
```

The optional Windows C++ build additionally exercises the shim against an in-memory native structure; it neither opens a session nor collects events. The unified Windows replay does not require a C++ compiler. GUID field order follows the [Windows GUID definition](https://learn.microsoft.com/en-us/windows/win32/api/guiddef/ns-guiddef-guid).
