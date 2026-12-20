# Corrected CPython 3.14.11 native runtime-only Windows proof — PASS

Fixed commit [`5cf190a298811390c9c9cd3379a6b57cd609e468`](https://github.com/eleancorleone-png/DistillFlow/commit/5cf190a298811390c9c9cd3379a6b57cd609e468), tree `7323ea1d790385f92882725d702aa9b68f483c34`, sole parent `b20cee936a83f0686f36b775f03f07a7654ec72e`; 6-file closure SHA-256 `26b3d41e9277f0dd4ee11f8c3fca5df8b7468828e8d650aa60836387538029b1`. [One actual Windows job: 50695176482 / 156431201803](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50695176482/job/156431201803) succeeded. No rerun. [Earlier HOLD](https://github.com/eleancorleone-png/DistillFlow/blob/78a2fd0287b846eca26656aee9e08ae3725ef398/.handoff/checkpoints/DF6-W09-PACKAGED-PRIVATE-READ-COMPANION-141/v1-cp314-runtime-only-hold-20261221.md) preserved.

Root cause insight: fixed verifying CPython 3.11.9 synthesizes `0o111` for Windows executable names in path-stat, but the handle-stat code does not add this. The previous check incorrectly required equality for Windows EXE mode across these two paths. It would reject at the first EXE reached; the earlier failure did not prove this was its first failing branch. Corrected fixture permits only that exact asymmetric difference for the two fixed Python EXE leaves while retaining same-source full metadata before/after, native ID, attributes/link checks, exact expected bytes, and all original live read handles. Other 35 files retain the existing full comparison; no security feature, rights, startup latch or installer changed. The fix was locally regression-tested and independently cold-reviewed.

Fixed independently checked [Python upstream ZIP](https://www.python.org/downloads/release/python-31411/) `52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964`; ordinary account used exact product `ecb7bd9898ba27b9a2ee5d3b5e83a5caf9f201266d59e4a2f1341ffea144ae11`. One logical doctor succeeded using the actual CP314 executable, while runtime and installed product native guards were held. Recheck, natural Job quiescence and all listed cleanup assertions passed. Timestamp-prefixed observed stdout, not script echo:

```text
2026-12-20T23:32:04.5481524Z DF3_PRIVATE_ACL_SEMANTIC_OK
2026-12-20T23:32:17.6067041Z DF3_BUILD_OK
2026-12-20T23:32:35.5651861Z DF_CP314_ORDINARY_EXACT_PRODUCT_INPUTS
2026-12-20T23:32:35.5652627Z DF_CP314_OFFICIAL_VENDOR_BYTES_ADMITTED
2026-12-20T23:32:35.5653299Z DF_CP314_ORDINARY_INSTALL_SUCCEEDED
2026-12-20T23:32:35.5653864Z DF_CP314_ALL_NATIVE_HOLDS_OPEN
2026-12-20T23:32:35.5654471Z DF_CP314_NATIVE_RUNTIME_AND_PRODUCT_GUARDS_HELD
2026-12-20T23:32:35.5655063Z DF_CP314_ACTUAL_DOCTOR_AND_RECHECK_OK
2026-12-20T23:32:35.5655647Z DF_CP314_NATURAL_JOB_ACTIVE_ZERO
2026-12-20T23:32:35.5744576Z DF3_PRIMARY=PASS STEP=RECEIPT REASON=OK INSTALL_WRITE=CONFIRMED CP314_GUARDED_DOCTOR=PASS RUNTIME_SOURCE_RECHECK=PASS
2026-12-20T23:32:36.4064561Z DF3_CLEANUP=PASS TREE=PASS PROCESS=PASS SOURCE_PRIVATE=PASS ACL_OWNER=PASS ACL_GROUP=PASS ACL_DACL=PASS ACL_EXACT=PASS PROFILE_ACTION=PASS ACCOUNT_ACTION=PASS ACCOUNT_SID=PASS PROFILE_RECORD=PASS PROFILE_PATH=PASS FIXTURE=PASS DISPOSE=PASS
2026-12-20T23:32:36.4112294Z DF3_ORDINARY_AND_READBACK_OK
2026-12-20T23:32:36.4727078Z DF3_BUILD_DIR=PASS
2026-12-20T23:32:36.4727794Z DF3_SOURCE_DIR=PASS
2026-12-20T23:32:36.4729568Z DF3_WORKSPACE_OWNER=PASS GROUP=PASS DACL=PASS EXACT=PASS
2026-12-20T23:32:36.4759836Z DF_CP314_RUNTIME_EXE_AUDITED_AND_CLEANUP_OK
```

No SDK/MCP native imports in this occurrence. No release actor, user bootstrap admission, actual user consent, actual VS Code on 3.14, real project, Owner PC, AWS, production model or formal gate. Next, intentionally narrow: verify SDK ABI/origins on exact CP314 without running doctor or repeating previous editor trials; continue real release / read-only installer chain independently.
