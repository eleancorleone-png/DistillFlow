# Q04 role R2 · Native W-only bounded status adapter

The Q04 R1 authority and all frozen NC05/E/K/W components are unchanged.
This candidate joins **one real R1 read-only status operation** to a local
Windows channel attached to a single pre-registered W process. It will not
grant, consume, seal, change permissions, launch anything, or emit GO. The
authority's raw/private CLI and credentials must stay behind the trusted
broker. Adding this route does not revoke a separately provisioned raw path.

- Trusted startup provides a non-inherited held process handle, a held
  TOKEN_QUERY handle, exact process PID and creation time, actual token
  identity record, scope digest, externally expected current head, per-run
  nonce, and short deadline. There is **no production enrollment source**
  or automatic registration in this change. The role is fixed to W.
- The protected endpoint is local, first-instance-only, one instance,
  reject-remote, with a random name. The DACL names trusted broker/SYSTEM
  and enrolled W (that ACE grants only FILE_WRITE_DATA plus SYNCHRONIZE).
  No generic writer access is granted to the W role by that ACE. No
  inbound ACL proof is inferred for a fixture where broker and W share SID.
- A fixed inbound message contains only W-status magic, pinned nonce,
  canonical scope digest, and expected current head. No request carries
  capabilities, PID, path, role parameters, bytes to archive, or actions.
  The dedicated verifier repeatedly checks the single connected peer PID
  against its held process, re-reads its current primary token and compares
  the exact token object against the retained primary handle, then compares
  user SID, integrity, elevation, session and token LUID data. It checks
  before accepting the message, around the real R1 status call, and again
  before returning a trusted local verdict. The status request is built
  in the broker with its private R1 W credential. It is not sent to the
  peer; the only result here is to the trusted caller that owns the gate.
- One lifetime, one request, no reconnection, no transport polling beyond
  a strict monotonic bound, no application retry, and no stored state
  transitions. Any query error, extra/short body, expired gate, other
  process or primary, wrong scope/head/nonce, unavailable latest authority
  state, or vanished peer returns HOLD and no dispatch. Concurrent removal
  of a ready process may suppress a reply, not create a possible effect.

## Test and evidence scope

Run python -IB test_role_gate.py -v from this directory. Hosted Windows
exercises a real local pipe, held primary-token API comparison and actual R1
SQLite read-only status; fixture-private process starts and temporary files
only. Other real same-SID process, genuine copied primary token object,
foreign role, mismatched nonce, oversized message and stale authority head
are denial controls. Test verifies the SQLite DB bytes did not change and
same-gate second use made no additional authority call. Linux runs exact
framing checks only.

Connected pipe peer and exact live primary-token association are **not**
evidence of per-message thread identity, impersonation absence, handle
delegation absence, provenance of all intended code, unrelated OS actor
isolation, or independent control-domain custody. Same-SID CI intentionally
does not claim those properties. Do not use this route as the production
registration/provider or any NC05 frozen port. A trusted startup must prove
that its enrollment and capability are current, actor separation and
effective DACL are real, originals bind same attempt/head, and that the
client is dedicated and prevented from re-delegating its endpoint. Formal
qualification and original-host validation remain HOLD.

Baseline: 37759239aa53f779fc59505b3b9e35890ac63e58. R1 authority source blob
9d40f74bbf86b62fd620403ea1abe19bc802d9bb. Reuses the observed
point-in-time developed behavior of
.handoff/model-tools/q04-nc05-retained-inputs-r1/nc05_dual_primary_assoc_r1.c
(485cc0e62d763d771a18a7651464ed592e57bb7c) and the hosted fixed W proof
(run 49157994232). These are not relinked and are not evidence of this
adapter's native test unless that test has a separate run receipt.

Windows docs:
- [Named-pipe access rights](https://learn.microsoft.com/windows/win32/ipc/named-pipe-security-and-access-rights)
- [CreateNamedPipeW](https://learn.microsoft.com/windows/win32/api/namedpipeapi/nf-namedpipeapi-createnamedpipew)
- [GetNamedPipeClientProcessId](https://learn.microsoft.com/windows/win32/api/winbase/nf-winbase-getnamedpipeclientprocessid)
- [Access tokens](https://learn.microsoft.com/windows/win32/secauthz/access-tokens)
