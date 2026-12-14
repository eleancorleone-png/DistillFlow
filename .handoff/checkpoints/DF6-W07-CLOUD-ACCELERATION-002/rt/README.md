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

### Windows synthetic C++ → Node check (R4)

In an [x64 MSVC developer prompt](https://learn.microsoft.com/en-us/cpp/build/building-on-the-command-line) with a Windows SDK, Python 3.10+ and the replay's Node runtime available, run from this directory in the full pinned dev tree:

```text
python -B -I -S replay-compiled-frame.py
```

No compiler is required by the separate ordinary replay. This optional check verifies LF-normalized digests for the C++ probe, both headers, Node test and frame adapter before compiling the in-memory probe alone, not the callback implementation. Keep the full pinned tree for the Node suite’s other dependencies. It compares the Windows context shim with the portable exporter before handing **272 unchanged bytes** to the existing Node suite. A zero exit and `status=passed_synthetic_only` require `windows_context_fixture=true` on Windows and `comparison.crossLanguage=true`. Do not add these 50 cases to the ordinary suite count. No session, worker, ETW provider, or real terminal is opened or verified. The comparison remains `native=not_run`, `HOLD`, unqualified; only the synthetic executable ran. The compiler output is temporary; failure identifies the stage and, for child-process errors, returns the exit code and a diagnostic digest without publishing raw logs.

On Linux, `python -B -I -S replay-compiled-frame.py --linux-fixtures` uses g++ and checks the same frame, without compiling or claiming the Windows context.

## Retained callback worker to RT snapshot (R5)

Windows x64, from the x64 MSVC Developer Command Prompt:

```text
python -B -I -S replay-compiled-frame.py --worker-fixture
```

The new worker seam observes the already retained thread handle (exact expected
thread ID) and queries its result only when a zero-time wait reports it
signaled. It never creates or controls a trace, waits on a trace session,
kills a worker, or closes the caller's thread handle. No context snapshot is
taken while the worker can still be writing or for an uncertain/failed thread
outcome. The two temporary fixture workers call the existing passive event
and buffer callbacks with in-memory records. No ETW API runs. The successful
worker's frame is compared as raw bytes against the already pinned Node
adapter. Still requires the product observer's own exact thread/context binding
and independent native STOP/drain evidence; a successful thread exit is not
proof of natural drain or real loss.

Win32 contracts: [WaitForSingleObject](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-waitforsingleobject)
and [GetExitCodeThread](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getexitcodethread).

## One-shot retained-worker projection (R6)

The observer-side `RetainedWorkerProjection` binds one exact retained thread
and callback context to its pre-dispatch provider, session, generation and
descriptor pins plus the configured callback-context address (not a persisted
identity). The controller retains lifetime ownership. Pending is non-consuming; a terminal readback, refusal or
unknown worker outcome is not re-entered on this observation object. A different context cannot supply a
successful word just because the correct thread terminated. No ownership or
trace control is inferred or acquired by the class. The existing
`--worker-fixture` uses this entry, tests a changed generation, an equal-fields different context and duplicate
take, and compares the real worker's same 272-byte frame in Node. The live
caller must still provide its own retained context binding, STOP/terminal
evidence, native drain and separately admitted observer.

## Owned isolated listener and durable readback (R9)

From the staged RT directory in the x64 MSVC developer prompt, run
`python -B -I -S replay-compiled-frame.py --owner-fixture`. This is separate
from R8's in-memory `--tail-fixture`. A private Win32 anonymous pipe supplies
only bounded fixture bytes; its worker dispatches the existing callbacks.
The controller retains both the exact worker and the pipe reader, ends the
writer, observes EOF and joins the worker. The existing joined-tail gate
runs before a one-shot read-end close or publication. HOLD teardown is not
a successful closure receipt. The reusable pipe closer is not for trace handles.

An independent Python process receives individual returns after dispatch
(not a copy of the observer counters), writes an exclusive temporary log,
flushes and fsyncs it. A fresh read-only process verifies the byte digest
and recomputes the tail. Nine cases: two valid fixture projections, altered
or missing log, wrong attempt, wrong worker, conflicting cut, queue drop,
and a final event without a closing buffer. The last must fail before a
readback is requested. The first projection also crosses the Node decoder.

This tests process separation, not an independent protected authority:
the same fixture supplies callback inputs and return notifications. Durable
means a flushed local temporary file reopened during this run, not a claim
of power-failure survival, trusted history, or rollback protection. No real
listener registration, ETW calls, production STOP, natural drain proof,
acceptance, or qualification. External results remain HOLD.

### Supervised owner lifecycle (R10)

The same `--owner-fixture` command now runs the nine callback scenarios
through a scoped control exchange and adds eight supervisor scenarios. The
existing endpoint supervises a single temporary child; no additional service
or installer is involved. READY does not release the private pipe. Only the
matching RELEASE permits dispatch. HEALTH checks both observed buffer
progress and the retained worker's pending state. The normal DRAIN instruction
ends the fixture input, joins, passes R8's independent tail gate and closes
before the candidate is returned. It does not call a tracing control API.

A scoped CANCEL closes only the fixture writer and joins without terminal
publication. Tests exercise cancellation before release and after progress,
a stale release, a duplicate release, early worker failure, zero owner exit
without drain acknowledgement, late nonzero owner exit after a complete
frame, and a stale drain. None may return a usable candidate. A test timeout
kills only the private fixture child and fails the suite, not an orderly cancel.

Per-attempt status is exclusively created in scratch and flushed with fsync
at each transition, including intent before sending a command. A fresh Python
reader checks its digest, owner PID, scope, worker ID, transition order,
candidate hash and exit result before the parent releases any frame. Additional
negative controls alter the expected frame hash, identity and status bytes.
This is an in-run, same-account fixture status, not a protected terminal,
permanent service, restart guarantee, authenticated authority or acceptance.

### Root coordination and worker liveness (R11)

In the same staged x64 MSVC developer environment, run
`python -B -I -S replay-compiled-frame.py --supervised-owner`. This separate
command exercises seven bounded control exchanges, not another count of the
17 earlier cases. No installation, service registration or ETW API is needed.

The existing owner now checks a fresh acknowledgement from its own pipe
worker before reporting health and again before taking the drain path. An
old signaled progress event is insufficient. A control byte stays out of the
callback log, cannot enter via the public event input and cannot satisfy
another probe after timeout.

The root fixture and the supervising endpoint are separate processes using
private, bounded JSON byte messages. BOUND allows only a matching RELEASE
or CANCEL. READY follows the worker's current acknowledgement. DRAIN must
match a fresh READY challenge and the same binding; the challenge correlates
responses, it is not authentication. Explicit cancellation, stale command,
control EOF or a silent controller at the tested decision boundaries all lead
to cooperative cancellation of this same child, not an admitted close or a
restart. The endpoint checks the R10 status readback and exit before reporting
through a separate result channel. The parent also checks the endpoint exit.

Expect `supervised_cases=7` and `root_coordination` reporting one DRAIN,
two CANCEL, two DISCONNECTED, one STALE_OR_INVALID and one TIMEOUT, with
`joined=true`, `status=HOLD` and `accepted=false`. This tests a private
process boundary, not an installed service, authenticated control domain,
post-DRAIN revocation, production STOP or natural drain.

### Read-only runtime staging (R12)

The existing compiled owner can also be exercised without the compiler or
Node in the runtime account. Build the pinned pair in a separate x64 MSVC
developer environment with the same flags as the Windows replay:

```text
cl.exe /nologo /TP /std:c++17 /EHsc /W4 /WX /utf-8 /Feframe.exe test-passive-owner.cxx ../../DF6-W07-CONTROLLED-PROGRESS-008/q03_rt_passive_008.cpp
```

Use absolute source paths and a fresh build directory. The host must verify
and retain the deployed image and Python source, supply the expected binary
digest from that build, and provide an ordinary, private, writable temporary
directory outside the program directories. This endpoint does not enroll an
identity, write a service configuration, grant access or confer authority.

* Set cwd to the read-only directory containing `frame.exe`; invoke the fixed
  `python.exe -B -I -S <staged>/tail-endpoint.py --supervised-owner`.
* Set TMP and TEMP to the same absolute scratch directory. TMP wins if set;
  never fall back from a bad assignment to another workspace or cwd.
* Send the 64 lowercase ASCII hex characters of the expected binary SHA-256
  to stdin without a newline and close the pipe. Verify exit 0 and the exact
  seven-case JSON described in R11: `cases`, `joined:true`, `accepted:false`
  and `status:"HOLD"` (the inner report only).
* Each run writes only short-lived status and return logs in a freshly
  created attempt directory under scratch. Failure or missing readback never
  implies successful shutdown. This remains private synthetic traffic.

The ordinary `replay-compiled-frame.py --supervised-owner` command uses the
same endpoint with separate temporary build and work directories and checks
that the latter is empty after a successful run.
