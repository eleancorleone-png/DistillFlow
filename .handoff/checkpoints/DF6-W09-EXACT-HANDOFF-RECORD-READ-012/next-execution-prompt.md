# DF6-V1-PREVIEW-SINGLE-INPUT-013 · 离线预览只接受单一明确输入

固定候选 `53ec7082e29f145778b97f8f2d0a5e85074c2227`。仅修已存在的公开安装后 `preview` 入参歧义：`--spec`、`--manifest-sha256`、`--out` 各有一个值。固定源码 `preview/launch.py` 在 argparse 接收后重建各字段，所以重复输入会悄悄采用最后一项；`distillflow/edit_cli.py` 的 direct preview 也需同样在 `_run` 前明确拒绝。相邻 prepare/trial/rt 已有只收一次行为，复用简单校验，不新增框架、不把输入当未知安全授权。不要用扫字符串误判正常完整路径；正向空格和等号写法、既有路径/摘要/结果与支持平台保持，固定短拒绝信息不回显原值或路径。

用已有公开合成 fixture 和同一判据跑旧/新：Windows 普通用户已安装入口 + direct preview 的适用环境；正常一次预览仍成功，三个字段任一个重复时父 launcher 未启动预览 child／direct 未进入 `_run`，不产新预览、不覆盖旧输出、不改夹具，不派发模型、不记录值。Linux 维持原平台门，不把 Windows native FILE 冒报可运行；跑继承 Windows/Linux 适用回归。固定源码、真实红/绿和停留状态；不改 send/reconcile、其他子命令、授权、正式状态、不扩大 PRD、不用真实数据/模型/网络产品、原机或额外费用。若向前核查已有同样的可靠拒绝，复用证据，不重复建设。
