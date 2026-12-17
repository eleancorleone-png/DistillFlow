# DF6-W14-CHECKOUT-FREE-CANDIDATE-FIRST-RESULT-036 · 条款 A 独立冷复核

未参与实现。只读核对 [C 定稿](https://github.com/eleancorleone-png/DistillFlow/blob/12a700e31a63c8f5661310567a16169e56a6d26e/.handoff/checkpoints/DF6-V1-INSTALLED-TASK-RESULT-HANDOFF-035/next-execution-prompt.md)、固定提交、Actions 作业及原日志；未另跑、未取得 ZIP 独立重算。模型、推理档位及资源实配 unverified。**仅云端预验证通过，公网领取局部 HOLD。CONTINUE，B 不触发。**

## 新增与反证

- [019](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49944087609/job/153939394316) 已从 0.16.0 套件执行首个计划，[023](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49952177025/job/153966654508) 已从 0.19.0 套件首用预览。[035](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49986753715) 已有隔离两臂与留存交接，Windows 620 通过、Linux 469 通过和 151 跳过，非本轮重跑。036 新增的是从固定外套件经随包安装器、普通安装、检查，到**同一次安装**产生可带走结果并在另一安装只读核对。消费路径不需要另取安装器、源码、构建或旧工作目录；不是新增编辑算法，也不是已有用户领取。
- 从 [035 产品 b898165a](https://github.com/eleancorleone-png/DistillFlow/tree/b898165a4e5dff57dbfadcb7b02375e7522072b8) 到 [036 工具 36388bd3](https://github.com/eleancorleone-png/DistillFlow/tree/36388bd376ca567066f8837a061c1a68df7aca85) 的三个直系提交只改工作流、工具及说明。未改产品、既有 015 产品逻辑、安装器或交接格式。两端各从固定提交在两个新目录构建并逐字对照；各消费本地一件，不是从远端下载同一文件。生产检出路径在消费时移开，使用单独见证脚本；不是整个作业免 Git、物理隔离或系统级访问遥测。说明书与 CI 路径相符，不是逐行运行说明书的证明。
- 两端实报外包 821387 B，SHA-256 `428d3572091ead3f8fa5e65dd0a4fbcc249fd8401711597d92573fe90112d005`；计算的 Git blob OID `153afd38aa0bc267715597ab281161435d843a35` 不是已上传对象或签名。四件仅 INSTALL.md、bundle_installer.py、distillflow-product.zip、kit-manifest.json。内包 0.31.0、796816 B、77 项加清单，SHA-256 `1f4f4693fb886b47f9e221bd622c356657e9b00178dee66ca1cb945cac5f915b`；安装器 SHA-256 `68420946ac158e5dcdfd57722d19e49fb4d61e08fb89dd59e326d2de03627ba3`。

## 失败与实测

- [首次](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49990967164) 与 [第二次](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49991193324) 均失败。Windows 已构建但停在 stage-native-pinned-existing-kit，尚无子进程回执；Linux 停在 fixed_kit_036_build。日志只定位阶段。代码对照显示 Windows 误把默认工作目录存在当作检出未移开，Linux 重定向先生成了 pins.json，违反空输出目录要求。第二次仅收紧公开仓与事件条件。[最终改动](https://github.com/eleancorleone-png/DistillFlow/commit/36388bd376ca567066f8837a061c1a68df7aca85) 检查实际原检出路径缺席和默认目录无 .git，摘要文件移至见证目录；未撤掉空目录检查。两次旧包钉均不能用于最终件。
- [49991309186 · Windows](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49991309186/job/154095370528)：临时普通 SID、非提升、独立用户配置加载及清理通过。Firefox 在同安装上显式选择留存，分步确认来自 CI 而非人工授权。默认与取消无件；原件不变，隔离副本 [2,2] 1/2 → [2,3] 2/2，状态 VERIFIED。见证在 SAVED、停止并退出后才按显示位置读件；移开原根，异目录新进程核读。
- [同次 Linux](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49991309186/job/154096311114)：4 项套件测试通过，非 root 安装。两端 doctor 仅 INSTALLED_SOURCE_CONSISTENT，错外钉、改包、错内钉或安装器钉、同版本覆盖均拒绝；额外及重复成员负例实测在 Linux。旧两个作业 skipped，不计通过。
- 不能只看绿色结论：缺 Windows 中继时，Linux 安装仍可成功并打印结果 HOLD。本次实见 MATCH_INDEPENDENT_LOCAL_REBUILDS 和 INSTALLED_LINUX_036_RESULT_READ_PASS。Windows 捕获实际文件，通过白名单、清理及摘要门才中继；Linux 从受掩码的同次输出解码，用原安装核读，不以 allowed() 生成输入。1799 B，SHA-256 `041703b9a64d3efc0d3215fca37ee5048fcb6ff63d9c0eb4d27450be8f23cda6`；两端拒错钉和改件。MATCH 仍是 origin=UNVERIFIED，重复样例摘要不认证独立来源、授权或唯一运行；Linux 不跑面板。

## 八维独评

1. 指令理解与执行准确性 9：分清获准准备和待批分发，未改产品凑通过。
2. 历史上下文及归档继承能力 10：复用旧构建器、普通用户安装和 035 同次结果通路，未重建协议。
3. 实质工程推进效率 8：打通从套件到结果，两个可避免的编排错误增加周转。
4. 独立解决问题的能力 9：两处失败就地修正，未要求原机。
5. 子 Agent 调度与成果整合能力 9：按套件、见证及跨作业衔接评价，不推定实际席位配置。
6. 源码实现及缺陷整改质量 8：修复后保留原门与拒绝覆盖；失败日志只定位阶段，后续自然维护可补安全原因码。
7. 证据真实性与幻觉控制 9：区分本地重建、同次结果和来源，公开领取未证。
8. 连续执行能力及无必要停工情况 9：双红后完成可做的联验，未以发布待批冻结开发。

034 为 9/10/9/9/9/8/9/9，035 为 9/10/9/9/9/9/9/9，036 为 9/10/8/9/9/8/9/9。效率、实现质量较上轮回落，未见连续下降。三次 036 运行所列 artifact 数均为 0，工作流无上传步骤、无 Actions 写权限，未启用 artifact 存储；未核账户账单。未见该 ZIP 公开或获专项许可的证据。须由 Owner 明确授权该件、公开分支与实际转交方式，核分发权和零新增费用后，才可发布并另以双端固定远端原件实下载验证。此限制只约束交付，不妨碍按 C 继续其他已授权工程。无真实业务、模型、受保护数据、原机或正式资格结论；W07、E03/E04、适用 U 门与阶段七不变，正式验收增量 0。

## 主执行自评（不代替独立评价）

9/10/8/9/9/8/9/9，CONTINUE，不触发 B。复用安装器和 035 已装行为且保留版本；两处本可预先发现的工作目录错误真实浪费了周转，最后没有降低检查。没有对外送出 ZIP，也不把相同摘要的重建叫作可领取；单独保留最小批准和同件远端验证条件，其他授权工作独立前行。
