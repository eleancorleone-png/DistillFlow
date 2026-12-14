# Q03 FILE compile/link-only composition candidate

Pinned existing source: DistillFlow dev-handoff 4fda820f9165ed26b3679da589ddba0729720289.
Place these two new source files in a sibling checkpoint directory. The compiler
then follows the already-pinned QUERY/STOP exporter and join, R3 held-anchor
ownership, and explicit current-authority phase adapters, rather than extending
or copying their implementations.

Caller supplies existing separately approved control/observer/custody provenance.
The API joins returned strict sequential QUERY/STOP bytes; requires the
qualified STOP proof provider before R3 opens a restrictive original reader,
requires a separately qualified fresh lease bound to that identical handle,
and invokes the three ordered authority phases. It returns only unsealed
local observation, preserves keeper metadata if phases fail, and never calls
StartTrace, ControlTrace, ETW providers, or a signing/sealing service.
An omitted or non-verifying provider cannot produce success.

Use an x64 MSVC 14.44.35207 / SDK 10.0.22621.0 developer shell. Supply existing
exact private AEM-backed observer/header, keeper and carrier inputs by
absolute paths and a detached, unchanged checkout at the pinned commit.
For the build script, use absolute paths for all parameters. It creates an
unused scratch directory, compiles /MD /W4 /WX, packs a callable static library,
and checks closure separately with an unexecuted /DLL /NOENTRY image. The
closure file is inspection-only: never load or execute it. Do not enable ETW,
change permissions, test live handles, generate roots, or bind real roles here.
The import libraries are kernel32, advapi32 and bcrypt plus the objects' /MD CRT.
The public source deliverable contains no private binaries. The actual closure repair required explicit kernel32, ucrt, vcruntime, and msvcprt import libraries; see the archived link receipt. The supplied build wrapper is a reproducibility candidate, not the exact command executed in the original-host proof.

Existing exact inputs for authorized internal retrieval:
- observer header SHA-256 ed9b149326e0ba6d79fc1e6e0e4371ab495d5eb03694bf8d923932eaa7180301
- OBS007 COFF SHA-256 dcf858e85f88070882f6506ecb95b4724430a63fefd51394d74a6fce9bb0bf36
- BR001 keeper COFF SHA-256 426dcea024a130c66cffc36db84ace9011e3c90f9ec16ce0fc107686e809c66e
- P008 carrier COFF SHA-256 369ac6213c27a93909088a0e781eddfc1800084abaf9c287a45675f6b8a85bcb

Actual this batch: Linux strict object compilation with existing ABI shim plus
three declarations for GetLastError/IsValidSid/GetLengthSid, real pinned keeper
and carrier source objects, then ld -r symbol closure. The Windows observer
remains external in Linux; no template stub stood in for real custody/signature
work. On original Windows, object build and inspection-only closure link succeeded after the explicit import fix. The closure image was neither loaded nor executed. See tests-receipts/native-closure.txt. No live role binding or ETW.
