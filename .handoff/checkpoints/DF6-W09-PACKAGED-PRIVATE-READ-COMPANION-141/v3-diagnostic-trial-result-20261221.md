# v3 hosted installed diagnosis: synthetic handoff PASS, cleanup HOLD

Owner authorized one diagnosis-only hosted Windows attempt with unchanged candidate and cleanup rules. [Job 156356278936](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50671471961/job/156356278936), fixed dispatch `79ecb91d8b2084242680eb839c3c005363107931`, first attempt. Actual sanitized markers:
```
DF3_BUILD_OK
DF3_PRIMARY=PASS STEP=RECEIPT REASON=OK PRODUCT_WRITE=CONFIRMED CURRENT=PASS STALE_REJECTED=PASS
DF3_CLEANUP=FAIL TREE=PASS PROCESS=PASS ACL_RESTORE=PASS ACL_OWNER=PASS ACL_GROUP=PASS ACL_DACL=MISMATCH ACL_EXACT=MISMATCH PROFILE_ACTION=PASS ACCOUNT_ACTION=PASS ACCOUNT_SID=PASS PROFILE_RECORD=PASS PROFILE_PATH=PASS FIXTURE=PASS DISPOSE=PASS
DF3_BUILD_DIR=PASS
DF3_HOLD_ACCOUNT_CLEANUP
```
Terminal job failure. On this occurrence only, the installed candidate with a scripted synthetic registration over real SDK stdio demonstrated successful current-scope read and stale refusal. The disposable account/profile/fixture/process tree/build directory passed cleanup. The exact checkout DACL/ACL after restore did not match; why Windows produced the difference is not established. The restore operation returning without failure is not byte-equivalent restore. The original prior trial remains HOLD with unknown primary/substep evidence; this result does not backfill it.

Next engineering work: create the restricted synthetic source directory before checkout and leave the shared/default workspace ACL untouched. Prove source exclusion under the ordinary fixture identity and cleanup/readback for the new root; do not relax previous product/authorization boundaries or rerun this attempt. No real model, actual VS Code host, Owner PC, user data, real consent, shared administrative independence, or formal acceptance established. No binaries or private data in this archive.
