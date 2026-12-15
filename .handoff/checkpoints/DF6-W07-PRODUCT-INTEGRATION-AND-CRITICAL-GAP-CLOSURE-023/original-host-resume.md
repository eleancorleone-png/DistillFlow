# 固定复现：R18 与 R23 组合分开

此回放只针对普通隔离夹具。禁止用生产原件/真实槽/已登记现行身份作为输入，不启动 ETW、发包、NC05 或 W08。R18 原版 232 输入及 31 组已在原机复现，结果存 `r18-original-now.json`。

## R23 固定源码

- DEV [c94b1f563f46](https://github.com/eleancorleone-png/DistillFlow/commit/c94b1f563f46c1103775b8c38c8d9a8ea67769e5) / tree `88b62e73cf7fbdc4dc996a0c02f772e4533c62fe`。
- FILE [eea2a294b13f](https://github.com/eleancorleone-png/DistillFlow/commit/eea2a294b13fe58408961512c99c6a9ccff0d460) / tree `fedabd6b9871fbcd2c5dd68780981ab8176c6a98`。
- W06 只从既有固定提交 `963685eecf5599109d6c8837c550fdc153bff5fc`、树 `3e1853c615883903cfbd83a430e933c801635596` 获取 `distillflow`。组合 runner 校验这对引用，从受信的固定 checkout 获取 Git 对象，不使用额外工作区修改的 Python 文件。
- `offline-replay/sources.json` LF SHA-256 `d4c1710badff05433c8bf487b19937bbf4aba9fb99ea1118e1dbc1fd0b3527d4`，DEV 191 + FILE 61。旧 R18 和已验 R22 产物不以重新命名代替改动后的执行。

在新受控隔离目录，用 Git 将两个精确固定 checkout 分别定位在 `dev`、`file` 并放置本归档给出的 `offline-replay` 文件。在原机 x64 VS Developer shell 运行（Python x64、Git、Node 18+、PowerShell、原机已验证 MSVC/系统 BCrypt）。TEMP/TMP/TMPDIR 使用自己有写权限的短本地目录，不改系统配置。

```powershell
python -B -I -S .\offline-replay\replay_r23.py W06_PINNED_CHECKOUT > combined.json
python -B -I -S .\offline-replay\verify_combined_receipt.py combined.json R18_ORIGINAL_NOW_JSON .\offline-replay\sources.json
```

第一个程序验证精确 HEAD/tree/内容，执行 31 组、与旧 B16 的兼容性及实际 B23 opt-in 和 Q02 回归。第二个程序检查记录的 SHA、引用、组名/数量、以及各组存在的资格/验收标志，始终只接受 synthetic 证明。兼容 rerun 的 DLL 原机真实 SHA `4b236cedda364e3587b2a4633cecd756b483f023219dde1b3b52eece07818fc7`；原机重建可有不同 PE 构件摘要，验证运行用的实际固定安装产物，不能假定任一同名 DLL 都受信。无需安装新服务。

需要继续产品化时，先满足独立真实授权、撤销、现行相位证明和受保护角色，不把夹具回调部署为权威。旧 C++ 私有头缺失、真实 FILE 交接、Q04、Q01/RT 的现场前置与新 Personal 契约采用，仍按各自独立边界。
