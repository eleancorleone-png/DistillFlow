# 034 云端实装及回归

[Actions 49983374687](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49983374687) 四项首轮通过。候选 `e5e41febee3826324103098056590cd06cb92908`、0.30.0、781720 B / 76 文件、Windows/Linux 同包 SHA-256 `bf0d5ed38467caf9739d5986757f95bbc09d4a6451d11a877000f283c4c4cb3b`。

- [Windows 回归](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49983374687/job/154069558277) 610/610；[Linux 回归](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49983374687/job/154069557858) 462 通过、148 平台跳过。新增测试方法 5：3 项双端，2 项 Windows 原生专库（额外记录先于 audit 拒绝、原源移走仍可按精确留存 RECOVERY）。
- [Windows 普通用户](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49983374687/job/154070055754) 无管理员提升、清理失败空。真实管道 CANCEL、过时挑战与正常输入分开；10 项额外拒绝。原源移走，旧规格、库和旧预览不变；只替换实际请求任务原文，旧摘要 2ea9940c…，新 71debba1…。单独同链控制：读成功进入数据库上下文 3 次、R30 retrieve 1、read_source 和新建/批准/交付 0；错钉、EOF、注入超时均进库 0。确认前可以读取指定规格；不是实际墙钟超时、零物理 I/O 或单次数据库读证明。
- [Linux 非 root](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49983374687/job/154069558232) 同包、该 Windows 专属入口实际拒绝，没有生成输出；另次解释器审计未观测目标打开、数据库或派生。不是系统遥测。Linux 浏览器未运行；Windows 默认/half/research Firefox 是旧回归。
- 保留 022 历史区分：旧无意图钉兼容入口仍可换题，传统固定旧意图钉拒绝。034 新单文件分支独立当前同意，未用旧批准。原机未用，无真实模型、受保护数据或正式验收。
