# 070 固定测试证据

[最终运行 50287855454 / attempt 1](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50287855454/attempts/1) 五绿。0.62.0 同包 87 文件 / 1007162 B / SHA-256 `7f128786d2a1bdf6da6a4fd3af6301afc51598e5485d061b058d4977b0d07ccb`。Windows 729 通过，Linux 576 通过、153 项平台跳过。

- Windows 实装与旧 Firefox：155112451797；Linux 非 root 实装：155110236921。两端的 installed 063 receipt 子项 `goal_change_070` 都在同一 runner 内从固定 069 安装对照观察旧 false、新 true，精确前后 [6,21)，目标未变时 LF 报告字节保持，目标改变时旧 pin 不交付；新 pin 与原生 056 UNSENT 字节相同。未主张两平台的报告 pin 相同。
- Linux 155122202710 仅原 035 同仓 1799 B 历史中继，069 与 058 回归保留，无新增传输。
- 保留 [首次范围防护断言红灯](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50282226627) 和 [第二次旧移动用例夹带目标改变的红灯](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50284490510)。后续分别收紧原中继接收 guard、拆分单测；产品逻辑未变。无正式验收增量。
