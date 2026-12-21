# 在固定候选里只读接回已确认的修订

适用范围：Windows 普通账户、明确选择的私有离线工作区。只适用于源码提交 `1fad667d04c37c18898d849a3f14e9a310440db6` 对应的 **未发布候选**。同为 0.91.0 的其他包不能替用。

| 文件 | 该候选验证时的 SHA-256 |
| --- | --- |
| 内层产品 ZIP | `ffaaedb29ae25804c72498dbaf6b4e9e5d3cbe0175470387334f05a38c170f80` |
| 外置安装器 | `792a3b7ab82e3d42f7c81b57c2a135f55a38cd9f21c55b578aee0a7122cace32` |

这张表用于识别候选，不是独立的信任来源。只有从另行可信交付的固定回执取得对应文件和摘要，并用原安装器的 `verify`、`install`、`verify-installed` 路径核对成功后，才执行安装树程序。没有可信交付物就停，不把旧四文件套件、包内清单或从收到文件临时算出的值当成信任依据。不改 Windows 安全设置。

## 重开前准备

适用于原结果和同一项目的修订结果均已成功留存的情况。原件仍只对应原稿，不会成为修订的当前判定。用你在本地操作当时单独保存的三项值：

- `OriginalBindingSHA256`：原结果留存时显示的 `binding_sha256`。
- `ReviewSHA256`：本次修订比较、确认提示及成功修订回执中的 `review_sha256`，不是展示内容的 `reviewed_display_sha256`。用 `review-revise-and-keep-result` 处理时，程序内部用这一值绑定修订，不必为同一次留存回填它；日后重开仍需要原先记录。
- `RevisedBindingSHA256`：本次修订的独立判定显示的 `binding_sha256`。确认留存修订和确认留存其结果是两次独立决定；只完成前一次不满足此页前提。

不要从这次待核验的结果文件反算这些值。缺任何一项、项目不符、受控访问不可用或写入结果曾不明时，先停下；不重写、不重发、不用猜出的摘要补一次。若已留存的判定本身是“不匹配”，不要把它当成任务通过。

## 先看状态，再按需看已确认意图

以下变量来自本地已有准备：`PythonExe` 是安装核验使用的同一可信 Python；`Bundle` 是刚核验的安装树；`PrivateFolder` 和 `ProjectId` 对应你选择的同一个私有项目。

```powershell
& $PythonExe -I -B -S "$Bundle\preview\launch.py" local-verify-result open-reviewed-revision-result --directory "$PrivateFolder" --project-id "$ProjectId" --expected-original-binding-sha256 "$OriginalBindingSHA256" --expected-review-sha256 "$ReviewSHA256" --expected-revised-binding-sha256 "$RevisedBindingSHA256"
```

默认返回 `LOCAL_RETAINED_REVISION_STATUS_ONLY`，只说明留存绑定匹配，不代表修订判定本身通过。只有确实要**在本地**看当前修订的目标和已确认要求时，才在同一命令末尾加 `--continuation-intent-preview`。这是只读，不跑模型、不改文件、不授权转交。草稿仍是 `UNSENT`，任务完成仍是 `UNKNOWN`。任一绑定不符时退出码为 2、无正文（`LOCAL_VERIFY_RESULT_HOLD`）。修订判定若以退出码 3 结束且有 `LOCAL_REVIEWED_REVISION_RESULT_KEPT` 回执，它仍是已留存的“不匹配”。预览可显示 `LOCAL_CANDIDATE_MISMATCH` 并提供已确认意图；原稿结果不是修订的判定，两者均不重算。预览不是通用脱敏，不要将私有输出粘贴到聊天。

[双留存 171](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50904378003)与[固定候选本地读取 175](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50907767409)是托管 Windows 合成证据，不是原机或正式验收。[177](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50909352493/job/157149738939)另证实一次临时合成授权下真实 VS Code 工具直调；它不是安装功能、自动模型接手、独立保管或发布。
