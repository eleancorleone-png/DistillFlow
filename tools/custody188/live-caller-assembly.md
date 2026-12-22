# DF188 real custody caller assembly: dormant until public recipient and source are pinned

These modules wire the verified no-AWS native envelope egress to the old Sydney
OIDC trust and add a strictly exact receiving path. No workflow is armed by
this commit. The approval remains unspent. To assemble one eligible caller:

1. On the approved experiment ref, bind exact existing branch parent and new
   head tree (including donor, drivers, upstream dependencies and public
   receiver recipient), first push and run attempt 1. Keep existing GitHub
   approvals, no admin bypass, no changes to the two AWS role policies. Keep
   legacy workflows inert; the name/source guard is not an alternate run
   authorization. Leave all normal branches untouched.
2. Run the reusable protected Reader readiness first under contents-read only,
   no OIDC. It must output the actual run/head/recipient digest. On fail,
   the ordinary Windows candidate and Writer must not start.
3. Reuse the exact verified native handoff shape from 6b934155a. Rotate the native
   experiment branch pins with two independent source identities: the approved
   live workflow head and fixed donor 84546b4. Do not spoof GitHub env/HEAD.
   Keep the approved Windows worker environment stripped; the installed host
   must never inherit Github OIDC or storage/Reader secrets. Prepare the exact
   approved role adapter and SDK and fixed donor codec in separate runner-only
   roots with ACL/cleanup proof, not in the deleted build/source roots.
4. In the already verified private stdin receiver slot, and only after original
   terminal + native account/profile/fixture cleanup, build/source deletion and
   restored owner/group/DACL gates, start entry.py Writer using the reserved
   isolated Python with boto deps. Set DF188_POST_NATIVE_CLEANUP from this
   actual control branch, not from input/child. Give exactly one bounded fresh
   legacy envelope on stdin. Assign its verified ready value from authenticated
   needs; fix DF188_TARGET_PIN to the independently approved Sydney target,
   shared by both jobs. Propagate only ciphertext/version_digest/scope_commitment
   as job outputs. Verify no originals, locators or login data reach logs.
5. Reader depends on both successful jobs. Give it actual Reader-only identity
   and exact private target from its existing protected environment. Keep
   branch/head/run identity and the fixed codec, upstream dependency hashes and
   audited local one-use claim. It authenticates context and decrypts the
   returned VersionId before creating the one-key, one-version read session.
   One conditional PutObject and one GetObjectVersion only. No List, HEAD,
   latest, denial probes, storage cleanup attempts or replays in this run.
6. Readiness, malformed receipt or role failure before dispatch is HOLD.
   Ambiguous side effect is UNKNOWN, never retry. No terminal claim solely from
   a yes-shaped return. After the test separately clean the approved temporary
   GitHub configuration; no changes to existing roles or bucket protections.

Status: awaiting receiver key and actual final caller rotation/review. Tested
native transport/cleanup in run 50933702527 and component gates in 50926656805;
neither run touched AWS or authentic independent custody. Evidence scope is
legacy single-preview and same-admin roles, not dual profile or cross-domain
qualification.
