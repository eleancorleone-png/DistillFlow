# 固定候选回归与事务日志

最终候选 `5d5f83892dcbd5e3728c2a238041acb31fdd73ef`，run 49922355006，attempt 1。首次实现 `b1a7eb3e` 的[运行](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49922160047)也是四项通过，独立复审发现 Quickstart 未告诉用户原始字节和可信 fixture pin；修订后的包摘要不同，以下使用新包的实际复跑而非继承旧证据。

## linux-package

[GitHub job](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49922355006/job/153864039690)

```text
{"candidate_commit": "5d5f83892dcbd5e3728c2a238041acb31fdd73ef", "candidate_tree": "8c356d7993096368275f8936ef62d7e385a7d393", "file_count": 62, "package_id": "distillflow-personal-cloud", "package_label": "distillflow-personal-cloud@0.3.0", "sha256": "bdf3f0b25d7afe625250b182fbffa71620295d582868d76113011cd60ae9a271", "size_bytes": 525508, "status": "PACKED_FILE_ONLY", "version": "0.3.0"}
{"candidate_commit": "5d5f83892dcbd5e3728c2a238041acb31fdd73ef", "candidate_tree": "8c356d7993096368275f8936ef62d7e385a7d393", "file_count": 62, "package_id": "distillflow-personal-cloud", "package_label": "distillflow-personal-cloud@0.3.0", "sha256": "bdf3f0b25d7afe625250b182fbffa71620295d582868d76113011cd60ae9a271", "size_bytes": 525508, "status": "PACKED_FILE_ONLY", "version": "0.3.0"}
{"bytes": 525508, "clean_builds_equal": true, "files": 62, "installed_launcher_help": true, "installed_standard_user": true, "installer_verified": true, "reinstall_refused": true, "sha256": "bdf3f0b25d7afe625250b182fbffa71620295d582868d76113011cd60ae9a271", "status": "LINUX_PREVIEW_BUNDLE_CHECKS_PASSED", "tamper_rejected": true, "windows_native_file_preview": "not_exercised_here"}
```

## regression (windows-2022)

[GitHub job](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49922355006/job/153864039854)

```text
Ran 446 tests in 26.795s
OK
```

## regression (ubuntu-24.04)

[GitHub job](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49922355006/job/153864040016)

```text
Ran 446 tests in 2.926s
OK (skipped=144)
PROFILE_R51=0: 9/9 portable policy checks pass
PROFILE_R51=1: 9/9 portable policy checks pass
```

## windows-package

[GitHub job](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49922355006/job/153864248030)

```text
{"candidate_commit": "5d5f83892dcbd5e3728c2a238041acb31fdd73ef", "candidate_tree": "8c356d7993096368275f8936ef62d7e385a7d393", "file_count": 62, "package_id": "distillflow-personal-cloud", "package_label": "distillflow-personal-cloud@0.3.0", "sha256": "bdf3f0b25d7afe625250b182fbffa71620295d582868d76113011cd60ae9a271", "size_bytes": 525508, "status": "PACKED_FILE_ONLY", "version": "0.3.0"}
{"artifact_sha256": "fd305d0c02f1057c78802e705600cd4a88272f9ac8556a2c50ee1ce09b6797f0", "fixture_unchanged": true, "manifest_sha256": "189926d85d463129eca895df4a001345c3d29eff9d7bce6b661d530c2922e6b3", "prepare_refusals": ["wrong_digest", "missing_approval", "wrong_length", "used_workspace"], "prepare_status": "PREPARED", "preview_status": "PREVIEW", "request_sha256": "9c8f0f41ffb9b6f55d070681f5affce7d295c544937ea0df9ddf080b3ec6a744", "status": "NATIVE_WINDOWS_STAGED_PREVIEW_PASS", "workspace_installer_exercised": false, "wrong_pin": "HOLD_NO_OUTPUT_OR_OVERWRITE"}
{"bytes": 525508, "files": 62, "owner_machine_acceptance": "not_run", "sha256": "bdf3f0b25d7afe625250b182fbffa71620295d582868d76113011cd60ae9a271", "staging": true, "status": "WINDOWS_VERIFIED_STAGING_SMOKE_PASSED", "windows_install": "not_run"}
{"status":"WINDOWS_STANDARD_USER_INSTALL_PASS","commit":"5d5f83892dcbd5e3728c2a238041acb31fdd73ef","run_id":"49922355006","run_attempt":"1","sha256":"bdf3f0b25d7afe625250b182fbffa71620295d582868d76113011cd60ae9a271","child_exit_code":0,"child_receipt":{"formal_w07_acceptance":false,"installer_init":true,"installer_published":true,"native_synthetic_preview":{"artifact_sha256":"78c685170cab527ec343bd4d291cf8f105f75fbeaaaec0b097f0c37269ff9026","fixture_unchanged":true,"manifest_sha256":"938868d17911ad0bda784b857e9ab4f225abfb6cd4c373f29fae29a935f9c62b","prepare_refusals":["wrong_digest","missing_approval","wrong_length","used_workspace"],"prepare_status":"PREPARED","preview_status":"PREVIEW","request_sha256":"9c8f0f41ffb9b6f55d070681f5affce7d295c544937ea0df9ddf080b3ec6a744","wrong_pin":"HOLD_NO_OUTPUT_OR_OVERWRITE"},"native_synthetic_transaction":{"approval_source":"external_ci_fixed_public_fixture_independent_digest_reconstruction","baseline":{"case_count":2,"failed":1,"passed":1,"results":[{"observed":2,"passed":true},{"observed":2,"passed":false}],"source_sha256":"247b1b9b6d41200b8d422d793f53d8b58650ffc82169ea7a0c31be11675d6730","status":"FAIL"},"bundle_sha256":"bdf3f0b25d7afe625250b182fbffa71620295d582868d76113011cd60ae9a271","candidate":{"case_count":2,"failed":0,"passed":2,"results":[{"observed":2,"passed":true},{"observed":3,"passed":true}],"source_sha256":"e42e659b717f574bf83cfce9f0dd2cdc77168c1765c44e65caadaccc945cb8d1","status":"PASS"},"candidate_commit":"5d5f83892dcbd5e3728c2a238041acb31fdd73ef","candidate_sha256":"e42e659b717f574bf83cfce9f0dd2cdc77168c1765c44e65caadaccc945cb8d1","diff_sha256":"9a89b29055a53d5dd1803fa551c55196c6ff760664c5cad9f76de4923b31420d","execute_reentry_same_terminal_receipt":true,"fixture_kind":"public_synthetic_ci_only","fixture_sha256":"b4b29bd2e2f03f1866076268291b11473dd5a6340b3991774dbdf928ec95a986","formal_w07_acceptance":false,"fresh_status":"VERIFIED","intent_sha256":"7edd9e43c0857278b530c0d624450449b148dde112412ab97700d03542b0746f","journal_sha256":"ff41f934e6001534c638f56723a19d720284807f6dba2aba98c37558c96a66ca","manifest_sha256":"b211017ec50f5fbcabb48e2b81dba0d161cac4ac50f34006d36aef5f44928c7f","original_sha256_after":"247b1b9b6d41200b8d422d793f53d8b58650ffc82169ea7a0c31be11675d6730","original_sha256_before":"247b1b9b6d41200b8d422d793f53d8b58650ffc82169ea7a0c31be11675d6730","owner_machine_acceptance":"not_run","phase":"complete","policy_sha256":"9c2106ed8cbc4fd5fe3c5631918da6fc6c359e4a1f6b2dce7f8ca38a4573c27b","preview_sha256":"be443a3f75c924a41170dbd62a2643885116f692960934c420a839ddce73b275","process_telemetry":"not_measured","proposal_sha256":"ac2a83671ee3a7ad0f36eee5518778e411c1450ba7170c0c89ba063be8ed0261","refusals_without_transaction":["MISSING_BOTH_APPROVALS","MISSING_APPLY_APPROVAL","MISSING_TEST_APPROVAL","WRONG_APPLY_APPROVAL","WRONG_TEST_APPROVAL","SWAPPED_APPROVALS","WRONG_FIXTURE_PIN","WRONG_PREVIEW_PIN","WRONG_MANIFEST","OUT_OF_SCOPE_ID","OVERLAPPING_SANDBOX","CALLER_CODE_PATH_REJECTED","VALID_DIGEST_WRONG_REQUEST"],"release":false,"request_sha256":"c57eaa462e2d0757f94f3e3031aa3ea5f9380d6cf2705c4c3e9055e4e236f44a","status":"NATIVE_WINDOWS_INSTALLED_FIXTURE_TRANSACTION_PASS","unchanged_status_journal_and_bytes":true},"owner_machine_acceptance":"not_run","phase":"complete","sha256":"bdf3f0b25d7afe625250b182fbffa71620295d582868d76113011cd60ae9a271","status":"WINDOWS_STANDARD_USER_INSTALL_PASS","tamper_rejected_without_publish":true,"token":{"builtin_administrators_sid_present":false,"builtin_users_sid_present":true,"is_user_an_admin":false,"sid_matches_ephemeral_account":true,"token_elevation":0}},"setup_problem":null,"cleanup_failures":[],"owner_machine_acceptance":"not_run","formal_w07_acceptance":false}
```
