# Native FILE commissioning split

Input: `ace27a4ffd3e86f9314ce203152b7979960940a1`. No changes to acceptance.

- Q03 personal [E1](../W07-Q03-Enrollment-Recheck-E1-20261212/receipt.json)
  contemplates independently verifiable same-host enrollment, protected
  role/image custody, independent current revocation, and held-root readback.
  [E2](../W07-Q03-FILE-Closed-Loss-E2-20261212/receipt.json) additionally
  requires retained original ETL and same-generation STOP; matching values
  or role labels do not prove independent custody or continuity.
- Q04 formal [revocation contract](../W07-Formal-First-20261212/revocation-contract-and-windows-entry-R1.json)
  explicitly excludes replacement or reset by candidate or shared Owner
  recovery of both current authority and custody references. This is not a
  new universal hardware requirement for Q03 personal. Where a shared
  controller can rewrite the Q03 evidence and its current reference under
  the applicable threat, local separation alone does not prove independence.
- Read-only original Windows observations: the synthetic Runner is enabled
  and directly in Users, not directly in Administrators or Performance Log
  Users. The superseded Runner remains disabled. This does not check every
  effective token or identify the actual ETL writer. Do not upgrade the
  synthetic Runner by granting it ETW roles automatically.

Before live capture: pin the actual admitted controller/effective writer,
verify allowed writes to that exact protected root and deny unauthorized
writes/delete/replace through STOP-to-read acquisition, verify separately
admitted current authority and observer/custody/readback, then reserve one
shared Q02/Q03 capture slot. No approved active provider was added and
no ETW was started.
