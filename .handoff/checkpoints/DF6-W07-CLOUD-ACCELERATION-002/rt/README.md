# Q03 RT passive callback projection
Run from the pinned dev-handoff tree:

```text
node .handoff/checkpoints/DF6-W07-CLOUD-ACCELERATION-002/rt/test-passive-snapshot.cjs
```

This offline adapter calls the pre-existing readiness, interlock, joined drain and terminal composition. Only after they agree does it compare the independently supplied **fixture** role mappings and worker-joined snapshots to each role's journal. The Win32 context's `matched_events`, `buffer_callbacks` and `other_events` are transported as canonical unsigned 64-bit decimal strings, not binary floating-point. Only completed matched callbacks and continued buffers are compared; other events are not counted as lost. Overflow, missing snapshots, wrong scope, mismatched marker context or different mappings, and reads outside the joined window stop projection.

An upstream adapter must separately authenticate the mapping from the logical scope to the real reader, session GUID, generation, provider, event ID and version. `WORKER_JOINED`, fixture times, and cross-role comparisons do not authenticate that adapter or actually join native workers. The passive callbacks themselves are not a native Controller. Neither natural drain nor independently protected terminal evidence has been verified on Windows here. An RT loss conclusion uses the original STOP `RealTimeBuffersLost` against its admitted baseline, never callback totals or FILE loss. See Microsoft's [ProcessTrace](https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nf-evntrace-processtrace) and [EVENT_TRACE_PROPERTIES](https://learn.microsoft.com/en-us/windows/win32/api/evntrace/ns-evntrace-event_trace_properties).
