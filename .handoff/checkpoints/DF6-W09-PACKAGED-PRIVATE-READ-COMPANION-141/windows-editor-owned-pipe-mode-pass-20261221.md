# W09 · ordinary Windows editor pipe mode/restoration witness
Exact source a8f05d9853ab064326fab61d2b5a7a9e05347e10; [Windows 50688110468 / job 156408793733](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50688110468/job/156408793733), initial attempt. Before starting the pre-existing SDK transport, the real editor child verified both inherited byte-client handles, changed both to PIPE_NOWAIT and verified both readbacks, restored both to PIPE_WAIT in reverse order and verified those readbacks. The mode probe did not read or write pipe payloads. The outer helper independently required the fixed restored-mode receipt plus previously scoped editor/installed synthetic read, wrong binding refusal, natural job exit and cleanup. New native helper SHA-256 4d46b7cc6f56d5b119d9e92b731bf630faeff2fae3d207305c7506c045cf63ef. Independent static review conditioned the claim on actual inherited handle privileges; no permission expansion or replacement pipe was used.
```
2026-12-20T22:23:27.9945446Z DF3_PRIVATE_ACL_SEMANTIC_OK
2026-12-20T22:23:55.8377015Z DF3_BUILD_OK
2026-12-20T22:25:11.0712954Z DF3_PRIMARY=PASS STEP=RECEIPT REASON=OK PRODUCT_WRITE=CONFIRMED CURRENT=PASS WRONG_BINDING_REFUSED=PASS
2026-12-20T22:25:13.1733511Z DF3_CLEANUP=PASS TREE=PASS PROCESS=PASS SOURCE_PRIVATE=PASS ACL_OWNER=PASS ACL_GROUP=PASS ACL_DACL=PASS ACL_EXACT=PASS PROFILE_ACTION=PASS ACCOUNT_ACTION=PASS ACCOUNT_SID=PASS PROFILE_RECORD=PASS PROFILE_PATH=PASS FIXTURE=PASS DISPOSE=PASS
2026-12-20T22:25:13.1764966Z DF3_ORDINARY_AND_READBACK_OK
2026-12-20T22:25:13.3571071Z DF3_BUILD_DIR=PASS
2026-12-20T22:25:13.3571461Z DF3_SOURCE_DIR=PASS
2026-12-20T22:25:13.3571806Z DF3_WORKSPACE_OWNER=PASS GROUP=PASS DACL=PASS EXACT=PASS
2026-12-20T22:25:13.3594469Z DF_W09_WINDOWS_PIPE_MODE_RESTORED_AND_CLEANUP_OK
```
Supporting [production session safety rules](https://github.com/eleancorleone-png/DistillFlow/blob/8583ad92a8f42c232fa2cc68706612e209eb3e3d/tools/PRODUCTION_READ_SESSION_SCOPE.md) and [Linux actual pipe chronology](https://github.com/eleancorleone-png/DistillFlow/blob/8bfebc66c584fdbb79f28c5de0a57ea499886cc9/tools/LINUX_STDIO_WITNESS_SCOPE.md) are separate evidence. The latter does not transfer Linux PIPE_BUF guarantees to Windows. This run does not prove raw EOF classification, direct Win32 order-to-transport delivery, data after cutoff, real consent, customer input, production readiness, or model/custody qualification. Next first isolate actual raw EOF after VS Code stops the same ordinary subprocess; ERROR_NO_DATA is not EOF. Do not repeat the mode check alone as a substitute.
