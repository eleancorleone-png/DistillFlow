# CPython 3.14.11 runtime-only Windows witness — HOLD

[Single run 50694800515 / job 156430047539](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50694800515/job/156430047539) failed at fixed commit `0b5859c18c898f95908de376da30b4a636718cde`, tree `4910cb314e475507dbb1c1ff3234b952d8afb04a`. Source closure inventory SHA-256 `418abbfd1bf9156c6256299585996dd90934af2eee4a838fd7d6ebc7a0f22acb`. No rerun. This is distinct from the earlier 3.11.9 guarded-start PASS.

Separately verified offline: the 12,663,205-byte official [CPython 3.14.11 embeddable](https://www.python.org/downloads/release/python-31411/) ZIP has SHA-256 `52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964`; published Sigstore bundle was checked offline by an independently loaded verifier, and a wrong digest was rejected. The 37 leaves were independently rehashed. Separate SDK ZIP `4f406c5357a9e1ceba626a5d45fe03f574feca555c0cb1833693d30e945f4329` was built twice from a pinned 32-wheel lock and matched 1,177 installed leaf hashes in offline inspection; that SDK did not participate in this Windows occurrence and no native import is claimed.

Hosted build reported OK, and the ordinary worker emitted only its first admitted-input checkpoint. It did not emit retained-runtime/installed guards, new doctor success, or pre/post recheck markers. Job exit was failure. Outer cleanup reported TREE unknown, with its other listed subchecks and outer build/source dirs and workspace ACLs passing. Do not infer installed-state outcome, that the new doctor ran, that no residue remained, or a cause from these markers. Next: trace exact source between the first checkpoint and guard-ready marker; diagnose any cleanup whitelist mismatch separately. Preserve this HOLD; no retry using its attempt or ordinary-user gate.

```text
2026-12-20T23:28:30.0103201Z DF3_PRIVATE_ACL_SEMANTIC_OK
2026-12-20T23:28:42.9981312Z DF3_BUILD_OK
2026-12-20T23:29:03.1913138Z DF_CP314_CHECKPOINTS=1
2026-12-20T23:29:03.7406877Z DF3_PRIMARY=FAIL STEP=RECEIPT REASON=EXIT INSTALL_WRITE=UNKNOWN CP314_GUARDED_DOCTOR=UNKNOWN RUNTIME_SOURCE_RECHECK=UNKNOWN
2026-12-20T23:29:04.6469156Z DF3_CLEANUP=UNKNOWN TREE=UNKNOWN PROCESS=PASS SOURCE_PRIVATE=PASS ACL_OWNER=PASS ACL_GROUP=PASS ACL_DACL=PASS ACL_EXACT=PASS PROFILE_ACTION=PASS ACCOUNT_ACTION=PASS ACCOUNT_SID=PASS PROFILE_RECORD=PASS PROFILE_PATH=PASS FIXTURE=PASS DISPOSE=PASS
2026-12-20T23:29:04.7239099Z DF3_BUILD_DIR=PASS
2026-12-20T23:29:04.7239662Z DF3_SOURCE_DIR=PASS
2026-12-20T23:29:04.7242202Z DF3_WORKSPACE_OWNER=PASS GROUP=PASS DACL=PASS EXACT=PASS
2026-12-20T23:29:04.7245200Z DF3_HOLD_EVIDENCE_UNKNOWN
2026-12-20T23:29:04.7247273Z DF3_HOLD
```
