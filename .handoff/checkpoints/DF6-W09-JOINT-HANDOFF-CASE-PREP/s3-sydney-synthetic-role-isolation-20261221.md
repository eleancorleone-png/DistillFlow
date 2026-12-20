# Sydney S3: bounded synthetic storage/role isolation PASS

2026-12-21 02:21 UTC+08 Owner-reported final AWS CloudShell output. Existing [failed provisioning attempts](s3-custody-pilot-sydney-hold-20261221.md) remain as recorded. No upgrade. The Owner manually created the dedicated Sydney bucket and confirmed versioning and block-all-public-access. This run reused it, did not create or delete a bucket, and separately checked owned bucket, region, all four public access block settings and enabled versioning before creating a writer role.

Fixed sanitized receipt:
```
DF_SHA256=db9391a844da2fe3528b638c7e8591de120a2d5b0295001f7de8e33cde27c07c
DF_RESULT=PASS_S3_SYNTHETIC_ROLE_ISOLATION_ONLY DF_CLEANUP=DONE_BUCKET_PRESERVED
```

The fixed synthetic fixture is 41 UTF-8 bytes (including final LF). Dot independently recomputed its SHA-256 and matched that receipt. AWS execution and cleanup are reported through the Owner-operated CloudShell, not independently re-observed by Dot. The bounded script could reach PASS only after a successful conditional create returning a non-null VersionId, 412 on repeated conditional write, 403 when writer attempted read-back, identical bytes using a separate role permitted only the exact version, 403 on unversioned read and on reader writing. Cleanup output is returned after removing both temporary roles and the exact stored synthetic object version; the Owner's bucket was preserved. No role names, account IDs, object versions, or private configuration are archived here.

Same AWS administrative domain and control session; no independent administrative custody, direct first acquisition of actual provider traffic, cross-process observation continuity, production retention, model interaction, actual model receipt, or formal V1 acceptance. Next meaningful storage increment is first acquisition by a properly separated observation controller and later independent exact-version read-back, rather than repeating the basic S3 tests. Other host work proceeds independently.
