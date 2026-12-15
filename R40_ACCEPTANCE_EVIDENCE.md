# W07 R40 · evidence stitching (not formal release)

The R39 SDK can now use `distillflow.r40_request_binding.reconcile_q01_context` to
join its exact read/send trace and validated R34 provider counters to a
separately observed request. Callers must retain independently approved
`observer_pin` and `association_pin`. The association binds the actual
event, attempt ID, request hash, unique provider ID hash and capture hash.
A digest is an integrity pin, not an enrolled observer or a signature.
Equal request bytes across two dispatches do not make them the same event.
The bridge retains UNKNOWN and opens no network connection or write path.
It reports provider counters and observer-reported counters separately, with
`physical_tokens=None` and `native_gate_accepted=False`.

Windows loopback tests use two actual processes and real bytes; their
provider, outer association, tokenizer and authority are synthetic. No paid
call, invoice claim, or new independent role. Do not substitute the fixture
for Q01 real observation or database-object qualification.

The optional `native/w07-rt-r40` adapter consumes retained Windows ETW v1 x64
control structure copies without making capture or STOP calls. It binds
the observed named target and independently supplied route/generation before
the inherited R15 raw mode, no-file, ordering and loss checks. Its tests
construct native ABI buffers; they are not observed ETW sessions or formal
`RealTimeBuffersLost` evidence. Existing unsupported or unknown states remain.

R31/R32 remain formally accepted only in their exact Personal SDK ranges.
This commit does not change qualifying roots, accepted evidence, W07 formal
stage status, W08 authorization or E03 prerequisites.

