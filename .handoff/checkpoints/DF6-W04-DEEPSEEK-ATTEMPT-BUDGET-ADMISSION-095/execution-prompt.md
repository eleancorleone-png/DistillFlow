# DF6-W04-DEEPSEEK-ATTEMPT-BUDGET-ADMISSION-095 | DeepSeek 单次费用准入（不发送实单）

固定读取 094 归档 `b30e3a645acd4f888eb52f1544bb3a8c7d4c0654`、AEM/nav `88c18dd599aa7cdd340c8c64f555e026fa1a12ac`、产品 `1a109aea00d607fe49f98037220326a06335f579`。只改现有源端 `edit_cli send` → `CodeEdit` → `DeepSeek`/R34 账本，复用 `_price(model,None)` 的现行保守预留（Flash ¥2.25）。不按输出长度重新估价、不调低预留、不更改累计 ¥100 总上限；以精确纳元表示可选单次硬上限，拒绝无效、重复、布尔、超界值，不让 preview/reconcile 或安装版 launcher 获得新发送入口。

核对公开请求的精确摘要后，CLI 在打开输出前做只读准入，拒绝单次超限、当前累计不足、未知或不可读账本；SDK 同样在写审批前拒绝，并将显式上限绑定到本次审批/账本之请求摘要、模型及费率版本。无该字段的历史记录和无 cap 调用保持兼容，不用 null/非法值降级。生成时对已绑定上限先只读检查，已知不合规不接触 Key 或余额，然后在已有 BEGIN IMMEDIATE 事务中重新核对同一请求、cap、累计限额和未决项，仍由原流程先持久化 UNKNOWN 再允许一次 POST。失败不回退、不重试、旧 UNKNOWN 不动。静态已知不合规必须无输出、无账本写；如已通过前置检查后才发生竞争或状态漂移，可以留下已有的 HOLD 审阅产物，但不得越门发送。

复用 Windows 原生 test_deepseek.py、test_code_edit.py、test_edit_cli.py；Linux 运行适用的纯准入/回归，Windows 专属用例如实跳过。全程替身且分别观察 Key 读取、余额 GET、POST，拒绝路径三者均零；证明 ¥0.02 在保守预留下无写阻断，覆盖精确边界、无效或重复 cap、旧账本重开/旧调用、并发的一次性及 UNKNOWN 不重试。无真实 Key、真实请求、原机、部署或 R57 改动；只证明产品可守住本地预算，独立接收/保管及真实试验仍未授权、未验收。按 A 冷评、固定回读归档；不另开治理轮。
