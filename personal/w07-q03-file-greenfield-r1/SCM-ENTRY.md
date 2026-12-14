# Q03 FILE SCM entry (build-only)

This AMD64 program provides the native service entry point only. It does not contain the controller, ETW capture, provider registration, or service installation logic. No settings were changed. No old slot or route was changed. Do not use it for production deployment.

The expected SCM behavior after registration at a later, separately approved test is START_PENDING to STOPPED, never RUNNING. Standard named startup without additional callback parameters reports Win32 1066, service-specific code 7301 until providers exist. Alternate callback argument shapes are rejected as invalid; the argument is not an identity credential. The source was reviewed separately for status ordering. A console invocation returned 1063; this does not observe the SCM state transitions. See [ServiceMain requirements](https://learn.microsoft.com/en-us/windows/win32/services/service-servicemain-function) and [start status semantics](https://learn.microsoft.com/en-us/windows/win32/api/winsvc/nf-winsvc-startservicew).

Native MSVC 14.44.35207, SDK 10.0.22621.0, from the x64 developer environment: `cl /nologo /std:c++17 /EHsc /W4 /WX /MD /O2 file-scm.cpp /Fe:file-scm.exe /link /INCREMENTAL:NO`. Then read-only `--describe` should print false readiness, an unknown argument should exit 87, and direct `--service` outside SCM should exit 1063.

Do not point the production capture route at this entry. The real current authority, protected custody and protected reader are still unbound. The old route is not independently fenced by this executable. A future registered check requires a pinned executable, a constrained service identity and a scoped rollback. It cannot establish independent control or close FILE acceptance.
