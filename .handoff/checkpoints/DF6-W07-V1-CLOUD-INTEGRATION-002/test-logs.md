# 回归日志摘要

固定提交 `f0fb1593e2859dec32df28a3a24c052cdbcb22e8`；attempt 1。以下为公开 runner 日志的原样结果行（移除时间前缀），与完整日志链接同时保存。云端日志可能到期。

### Job 153859633484

[GitHub job](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49921090911/job/153859633484)

```text
test_old_schema_refuses_without_migration (test_r56_q01_effect_boundary.ProtectedEffectTest.test_old_schema_refuses_without_migration) ... ok
Ran 446 tests in 2.770s
OK (skipped=144)
PROFILE_R51=0: 9/9 portable policy checks pass
PROFILE_R51=1: 9/9 portable policy checks pass
```

### Job 153859634101

[GitHub job](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49921090911/job/153859634101)

```text
{"candidate_commit": "f0fb1593e2859dec32df28a3a24c052cdbcb22e8", "candidate_tree": "f6efbd11cf4637be8475cfe8aa30d420f12dcea6", "file_count": 61, "package_id": "distillflow-personal-cloud", "package_label": "distillflow-personal-cloud@0.2.0", "sha256": "ed369ac437b0c370965a4298701ce3ab9bc1c2dd255bec3dc2d661307a5b9555", "size_bytes": 513095, "status": "PACKED_FILE_ONLY", "version": "0.2.0"}
{"candidate_commit": "f0fb1593e2859dec32df28a3a24c052cdbcb22e8", "candidate_tree": "f6efbd11cf4637be8475cfe8aa30d420f12dcea6", "file_count": 61, "package_id": "distillflow-personal-cloud", "package_label": "distillflow-personal-cloud@0.2.0", "sha256": "ed369ac437b0c370965a4298701ce3ab9bc1c2dd255bec3dc2d661307a5b9555", "size_bytes": 513095, "status": "PACKED_FILE_ONLY", "version": "0.2.0"}
{"bytes": 513095, "clean_builds_equal": true, "files": 61, "installed_launcher_help": true, "installed_standard_user": true, "installer_verified": true, "reinstall_refused": true, "sha256": "ed369ac437b0c370965a4298701ce3ab9bc1c2dd255bec3dc2d661307a5b9555", "status": "LINUX_PREVIEW_BUNDLE_CHECKS_PASSED", "tamper_rejected": true, "windows_native_file_preview": "not_exercised_here"}
```

### Job 153859634566

[GitHub job](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49921090911/job/153859634566)

```text
test_duplicate_provider_id_is_quarantined_not_counted (test_r40_request_binding.Bridge.test_duplicate_provider_id_is_quarantined_not_counted) ... ok
test_old_schema_refuses_without_migration (test_r56_q01_effect_boundary.ProtectedEffectTest.test_old_schema_refuses_without_migration) ... ok
Ran 446 tests in 25.723s
OK
```

### Job 153859845825

[GitHub job](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49921090911/job/153859845825)

```text
{"candidate_commit": "f0fb1593e2859dec32df28a3a24c052cdbcb22e8", "candidate_tree": "f6efbd11cf4637be8475cfe8aa30d420f12dcea6", "file_count": 61, "package_id": "distillflow-personal-cloud", "package_label": "distillflow-personal-cloud@0.2.0", "sha256": "ed369ac437b0c370965a4298701ce3ab9bc1c2dd255bec3dc2d661307a5b9555", "size_bytes": 513095, "status": "PACKED_FILE_ONLY", "version": "0.2.0"}
{"artifact_sha256": "6c8e82745451cbb7eea62cc77d713337048d8116f5b3a1dcae7eff94388b9be8", "fixture_unchanged": true, "manifest_sha256": "e9967f6c488c7364e5c5b2fffb2419b124163aaf6fdc66d8eeddf10e1e23cc13", "prepare_refusals": ["wrong_digest", "missing_approval", "wrong_length", "used_workspace"], "prepare_status": "PREPARED", "preview_status": "PREVIEW", "request_sha256": "9c8f0f41ffb9b6f55d070681f5affce7d295c544937ea0df9ddf080b3ec6a744", "status": "NATIVE_WINDOWS_STAGED_PREVIEW_PASS", "workspace_installer_exercised": false, "wrong_pin": "HOLD_NO_OUTPUT_OR_OVERWRITE"}
{"bytes": 513095, "files": 61, "owner_machine_acceptance": "not_run", "sha256": "ed369ac437b0c370965a4298701ce3ab9bc1c2dd255bec3dc2d661307a5b9555", "staging": true, "status": "WINDOWS_VERIFIED_STAGING_SMOKE_PASSED", "windows_install": "not_run"}
{"status":"WINDOWS_STANDARD_USER_INSTALL_PASS","commit":"f0fb1593e2859dec32df28a3a24c052cdbcb22e8","sha256":"ed369ac437b0c370965a4298701ce3ab9bc1c2dd255bec3dc2d661307a5b9555","child_exit_code":0,"child_receipt":{"formal_w07_acceptance":false,"installer_init":true,"installer_published":true,"native_synthetic_preview":{"artifact_sha256":"a5a91769c39447cce0f37512eae50e890eef78da65fa771c9c0cf84f9267bc12","fixture_unchanged":true,"manifest_sha256":"51ccab53fd3ca2adeb225fca20a477f016e31827c6fcb1a83326be570fe28626","prepare_refusals":["wrong_digest","missing_approval","wrong_length","used_workspace"],"prepare_status":"PREPARED","preview_status":"PREVIEW","request_sha256":"9c8f0f41ffb9b6f55d070681f5affce7d295c544937ea0df9ddf080b3ec6a744","wrong_pin":"HOLD_NO_OUTPUT_OR_OVERWRITE"},"owner_machine_acceptance":"not_run","phase":"complete","sha256":"ed369ac437b0c370965a4298701ce3ab9bc1c2dd255bec3dc2d661307a5b9555","status":"WINDOWS_STANDARD_USER_INSTALL_PASS","tamper_rejected_without_publish":true,"token":{"builtin_administrators_sid_present":false,"builtin_users_sid_present":true,"is_user_an_admin":false,"sid_matches_ephemeral_account":true,"token_elevation":0}},"setup_problem":null,"cleanup_failures":[],"owner_machine_acceptance":"not_run","formal_w07_acceptance":false}
```

## 已保留的前序失败

- [首次接续源码回归](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49920168254)：Linux 的 Windows-only 测试入口缺 OS guard；Windows 23 个 FILE 测试因 8.3 路径被正确拒绝，2 个 R56 夹具数据库句柄未关闭，1 个 R40 理由断言失败。
- [第一版集成](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49920498469)：Linux 包、Linux 回归及 Windows staged 通过；[Windows 普通用户作业](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49920498469/job/153857689498)在进入子进程前因解释器发现而失败；[Windows native](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49920498469/job/153857518095)再现 25 errors 和 1 failure。

```text
distillflow.file_personal.FilePersonalError: HOLD: DB_ALIAS
PermissionError: [WinError 32] The process cannot access the file because it is being used by another process: 'C:\\Users\\RUNNER~1\\AppData\\Local\\Temp\\tmprh_zg0a_\\authority.sqlite'
PermissionError: [WinError 32] The process cannot access the file because it is being used by another process: 'C:\\Users\\RUNNER~1\\AppData\\Local\\Temp\\tmp3qs2ox_p\\authority.sqlite'
AssertionError: 'ATTEMPT_UNCERTAIN_OR_NOT_DISPATCHED' != 'PROVIDER_ID_CONFLICT'
FAILED (failures=1, errors=25)
{"status":"WINDOWS_STANDARD_USER_INSTALL_HOLD","commit":"4a7fe5d7436977524f38acdfb8d74d80d84b0683","sha256":"354695a8cf82bf83c26846b83043e6a002e73dc44dcbffcf261f0671faba0bad","child_exit_code":null,"child_receipt":null,"setup_problem":{"exception":"CommandNotFoundException","phase":"build-pin-matched-bundle"},"cleanup_failures":[],"owner_machine_acceptance":"not_run","formal_w07_acceptance":false}
```
