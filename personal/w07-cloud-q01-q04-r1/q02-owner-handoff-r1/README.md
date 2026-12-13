# Q02 single read-only handoff R1 — NOT an authorization

No original host has been queried here. Wait for explicit owner approval to
resume the original and perform this one non-elevated read-only probe. Neither
a connected machine, a flag nor a valid report grants that approval.

Trusted deployment layout: place this directory alongside q02-readiness-r1
under personal/w07-cloud-q01-q04-r1. Use exact LF Git bytes on a quiescent
trusted checkout (no auto-CRLF conversion or untrusted paths). Verify owner.py
out of band against 222bb1e8339e1466b1001027c18315e6084dff5c285b7d82242eb203974526a7
and its reviewed revision. The launcher rechecks two fixed sibling files:
readiness.py (ae225991...b61bc) and windows-receipt.json (1e175272...fa30b).
Use a pre-approved trusted absolute Python 3.10+ executable, isolated mode,
no site or bytecode caches. No installer, elevation, permission changes,
fallback interpreter search or automatic retry. A missing prerequisite is HOLD.

1. After explicit approval the coordinator generates and privately retains a
   fresh random 128-bit nonzero lowercase hex attempt (32 chars), binds the
   approved host and exact program revision separately, and issues it once.
   Do not reuse a prior cloud or local attempt. The script has no persistent
   state and cannot enforce external approval, replay prevention or provenance.
2. Only on that original machine, replace placeholders with trusted values:
   PYTHON_EXE -IBS owner.py --owner-approved-readonly-once EXPECTED_ATTEMPT
   Use a bounded invocation (external 30s timeout). Collect only its single
   ASCII stdout line, maximum 4096 bytes, and exit code over the private
   channel. Missing output, failure or timeout: hold; do not reissue.
3. On the trusted offline side, supply exactly that one line as closed stdin
   and the independently retained EXPECTED_ATTEMPT (not read from the report):
   PYTHON_EXE -IBS owner.py --compare EXPECTED_ATTEMPT
   Never append logs, extra lines or metadata. Both stages return 0 for a
   match against the fixed profile only; 3 for reported build/ABI/export
   drift; 2 for invalid input or unavailable dependency. All paths retain
   HOLD_SOURCE_SCOPE. No source approval, native qualification or Q02 pass.

Success/drift input wire format: one sorted compact DF-Q02-CAPS-1 JSON object,
domain future_owner_readonly_r1, attempt, program_sha256 (the fixed readiness
module, not this launcher), three basis digests and surface containing only
version_log, pointer_bytes, process_machine, native_machine, exports. CLI does
not print user, machine, registry, path, SID, token, handle or address details.
The 8 fixed public API names are only resolved; no tracing or TDH query, raw
event inspection or file/registry inventory. The offline comparator returns
a diagnostic digest and differing fields. The report is unsigned and
self-described; only the caller can establish how it was obtained.

Offline regression (no owner approval required; synthetic report controls only):
    python -IBS test_handoff.py ../q02-readiness-r1

Pinned hosted comparator: run 49156680108 job 151215782941, source 86f87e6de5c34e0d0259b4eb93c6767c475254cc.
Only compare capabilities to that host. No joining of sessions or authority.
Existing hosted run already resolved the eight names on Windows Server 2025;
repeating it would not identify what this PC supports. A future cloud-only
check could test isolated packaging/console transport if Windows-specific
framing fails, but must not dispatch the owner entry or impersonate its domain.
Independent evidence of scoped source acquisition, real event/file identity
and protected same-generation decoder input remains outside this tool.
