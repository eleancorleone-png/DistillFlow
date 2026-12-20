# Personal release delivery / Windows offline guarded start — engineering PASS

Owner direction: use the official DistillFlow GitHub Releases, a fixed version and independently verified SHA-256, with installation and startup integrity. No extra commercial distribution infrastructure by default, no Windows security bypass and no rerun of the previous VS Code synthetic coverage.

GitHub [immutable releases](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases) can lock release tag/commit/assets. Prefer attaching all assets to a draft before the independently authorized publication. Review an expected hash record outside the release asset and verify downloaded actual attachments; a same-bundle hash is not an independent source. Keep host trust and Windows execution policy in force. No tag/Release was created in this work.

## Fixed candidate and independent check

0.92.0 product ZIP reproduced from the fixed builder; 1,259,554 bytes, SHA-256 `ecb7bd9898ba27b9a2ee5d3b5e83a5caf9f201266d59e4a2f1341ffea144ae11`. Original installer: 24,820 bytes, `6233f43079b21cabab3c4b70ca3216252776df4848cfea5ac1b263fa2daec3ba`. New integrity entry starts disabled for Windows delivery; SHA-256 `b5dc02ce6d1df77b672dd47f6aa523929f61693ed36a04334f8f5eb800a9472f`; inventoried offline candidate manifest `900152d158398537c51dce3dfa16fbd3a462bcbdfa142f2774bd4b467a57aa46`. Stand-alone ordinary Linux local check ran the real installer, independent full installed-tree check and real doctor (4 focused behaviors). Cold review checked the three offline artifacts separately from the withheld editor witness assets and verified that expected digests must come from outside the tested executable and release.

## New Windows run only

[Run 50693153867 / job 156424806502](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50693153867/job/156424806502) succeeded from fixed commit `c64556ee97594ada76516b9c742eabc3d0459f3c`, tree `ed07be96ef59c7fab7e9a3da7278f7c8583abce6`, sole parent `b20cee936a83f0686f36b775f03f07a7654ec72e`; six-file inventory `c2be3af7fbf4b2c421592d910099b303f519a382053618f030a42122a495a479`. The fixed release-disabled entry was used in a sole gated CI worker with an in-memory test-only enablement. Ordinary install, native retained read handles and same-tree recheck surrounded the only real doctor launch. Native sharing tests requested write/delete handles for one disposable leaf without writing/deleting during the held guard. A wrong product pin and a leaf changed after guard release did not start another child. Job reached natural zero; project-independent temporary materials and ACLs cleared. Raw emitted markers (not script echo):

```text
2026-12-20T23:12:24.3362355Z DF3_PRIVATE_ACL_SEMANTIC_OK
2026-12-20T23:12:34.8737909Z DF3_BUILD_OK
2026-12-20T23:12:54.9039838Z DF_V1_GUARD_ORDINARY_EXACT_INPUTS
2026-12-20T23:12:54.9040255Z DF_V1_GUARD_ACTUAL_DOCTOR_NATIVE_HOLDS_AND_RECHECK_OK
2026-12-20T23:12:54.9040606Z DF_V1_GUARD_WRONG_PIN_AND_CHANGED_LEAF_NO_CHILD
2026-12-20T23:12:54.9040875Z DF_V1_GUARD_JOB_NATURAL_EXIT_ACTIVE_ZERO
2026-12-20T23:12:54.9108933Z DF3_PRIMARY=PASS STEP=RECEIPT REASON=OK INSTALL_WRITE=CONFIRMED GUARDED_DOCTOR=PASS WRONG_PIN_AND_CHANGED_LEAF_REFUSED=PASS
2026-12-20T23:12:56.1013912Z DF3_CLEANUP=PASS TREE=PASS PROCESS=PASS SOURCE_PRIVATE=PASS ACL_OWNER=PASS ACL_GROUP=PASS ACL_DACL=PASS ACL_EXACT=PASS PROFILE_ACTION=PASS ACCOUNT_ACTION=PASS ACCOUNT_SID=PASS PROFILE_RECORD=PASS PROFILE_PATH=PASS FIXTURE=PASS DISPOSE=PASS
2026-12-20T23:12:56.1051731Z DF3_ORDINARY_AND_READBACK_OK
2026-12-20T23:12:56.1577186Z DF3_BUILD_DIR=PASS
2026-12-20T23:12:56.1577486Z DF3_SOURCE_DIR=PASS
2026-12-20T23:12:56.1578643Z DF3_WORKSPACE_OWNER=PASS GROUP=PASS DACL=PASS EXACT=PASS
2026-12-20T23:12:56.1601917Z DF_V1_GUARDED_START_ENGINEERING_ONLY_AND_CLEANUP_OK
```

Remaining: release bootstrap and independently pinned full interpreter/stdlib/DLL provenance (the runner's pinned setup action/version is engineering-only), actual product Windows distribution entry, and the separate real VS Code companion/authenticated personal confirmation. Do not distribute the engineering editor witness archive. No releases, original-machine execution, live model, AWS or formal acceptance. No previous VS Code test replay.
