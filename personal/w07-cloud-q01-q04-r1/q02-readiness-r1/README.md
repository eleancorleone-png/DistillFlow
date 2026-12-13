# Q02 fixed consumer readiness, R1

No SDK installation, kernel or system logger, manifest query, trace operation,
event collection, identity/file inventory or original-machine dispatch. The
first-attempt-only Windows workflow runs an ASCII Python script through stdin.
Only its own process ABI and 8 specifically named exports in three System32
libraries are requested. A name being resolved is not proof of call success,
module provenance, native SDK presence, capture scope or safe decoder custody.
The logged OS build is a drift hint, not a feature test. ReOpenFile is a
future dependency; this is not a claim it was exercised by the three baselines.

The offline review, Python 3.10+ with exact LF sources in a trusted directory:

    python -BS test_readiness.py TRANSFER_JSON SCHEMA_JSON CUSTODY_JSON

Receipt references (under personal/w07-cloud-q01-q04-r1, SHA256 in readiness.py):
* 89ea063f5b1358526f278496bb2db4baf8105671 q02-buffer-transfer-r1/windows-receipt.json
* q02-kernel-schema-r1/windows-receipt.json (run 49154176572)
* 734cecfc9c6afb19182db85d9bf79d916351d578 q02-held-etl-receipt-r1.json

These are unrelated runs, not a joined capture. The test rehashes three
earlier receipts, checks their build log and runs synthetic parser checks.
For hosted review require the exact source pin, successful sole attempt and
external run/commit record; feed the result's manifest string as ASCII bytes
to compare(raw, "hosted_r1", expected_attempt, expected_script_sha256). Use
the distinct ATTEMPT line, not the manifest itself, for expected_attempt.

After explicit original-host authorization only, a separate trusted caller
may use the same surface() and wire() (no hosted marker) with domain
"future_owner_readonly_r1", fresh caller-pinned attempt and LF script SHA.
Never replay the hosted result as original-host input. Windows runs must be
labelled separately. The caller must independently establish environment and
source: these reports are unsigned. The script alone has no original-host CLI.
Missing data, incompatible ABI or build drift requires review, never a retry
or permission change. Even full match leaves HOLD_SOURCE_SCOPE:
authenticated producer, same-generation consumer-handle provenance, scoped
source capture and independent custody are not tested.

Microsoft Learn:
https://learn.microsoft.com/en-us/windows/win32/api/wow64apiset/nf-wow64apiset-iswow64process2
https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-loadlibraryexw
https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-getprocaddress
https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nf-evntrace-opentracefrombufferstream
https://learn.microsoft.com/en-us/windows/win32/api/tdh/nf-tdh-tdhgetmanifesteventinformation
