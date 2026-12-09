# W07 — reviewed remediation batch

Date: 2026-12-09. Scope-limited source, build and diagnostic evidence; no acceptance upgrade.

| Lane | Verified scope | Remaining gate |
| --- | --- | --- |
| Q01 | G16 supplies both existing adapter symbols; G17 links the original warrant-validation slice and checks it before the observer exchange. Independently inspected package, object ABI and no-entry DLL. | Actual authorized Broker initialization, enrolled observer/key/original channel binding, and the same real send and acknowledgment. No target launch or model request. |
| Q02 | E3 detached preflight verifier checked against frozen native layouts; 26 author checks, reviewed statically. The previously missing F1b dependency was located byte-exact in its pinned parent. | The recovered binary checks identities only; it does not collect FileIO. Independent issuer/observer enrollment, controlled FileIO workload, native trace and final stop/absence evidence remain required. |
| Q03 | One elevated read-only pair returned fresh empty results on the same query: cold 381.49 ms, prewarmed 81.61 ms. | This is one sample, not a historical attribution or end-to-end speedup. No Sandbox guest or ETW session ran. |
| Q04 | The receipt store preserves original bytes and seals the local chain. Independent on-disk rerun 27/27. Native commissioning preparation was reviewed against four project packages. | Independent signing and original-file readback, trusted expiry/revocation, one-use authority and protected deployment. No service or Candidate ran in this batch. |

Reusable lessons: a pipe creator is not the independently enrolled observer; an identity probe is not a FileIO collector; move helper startup outside the timing window without caching the measured result; a durable local seal is not verified external authority.

Reviewed SHA-256:
- Q01 G16 package: `7a13f78fcf35a368c08c1747e582c4d69a23bf908dd97b4d6f9c2b11a4023afb`.
- Q01 G17 package: `96bd74c6154e9ba8bb2dcd650f48e6daa4345921f097310caa4861063a98fe42`.
- Q02 E3 package: `ab2b30fbf144ecd4094173fa59ac75ae4c4c0ad906aaf9628c99e3913b2ffdbe`.
- Q03 RT27 package: `faab52c66c25faf80eb7d4362001af867003bb9ded23fe9c4ae64199b6a5001a`.
- Q04 SQLite seal source: `429b7bd14a6a7babd368f69bcd6ca202076eb909d100f5e12dfa63d74d30eaae`.
- Q04 commissioning preparation: `0394a680ac1ac51fd3b152ead5a4daf048ec079da8a3235b0e980fb3f7d67a1d`.

Formal acceptance: **not passed**. No phase transition.
