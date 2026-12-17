# 025 固定 Actions 与失败

[49958896660](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49958896660) 四项成功，精确提交 `e244335356d985da4b644478dad30ed3c802ddc1`，0.21.0 包 673262 B/70 项，SHA-256 `8b08011f6bbda38d5aaf771545bf83b3edddeaec2e955ce378966ea23fe6d783`。

- [Windows 回归](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49958896660/job/153988939577)：555/555；[Linux 回归](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49958896660/job/153988939412)：411 通过、144 平台跳过。新增两项确定性过期边界测试：派生时过期不进入真正消费，序列化后最终状态核对期间过期不交付。首版不是这些新增测例的红对照实跑。
- [Windows 实装](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49958896660/job/153989384039)：普通身份、非提权、临时 SID 匹配，清理空。006 重启检查与旧交接均通过。新入口得 1743 B 上下文，数据范围 [0,23)，实际 1 次 derive+consume 与 23 B 加载、复用 0；独立按字段读回，非仪器化再读也一致。拒绝 17 类范围、来源、当前状态或组装过程变化，另确认旧票重放和旧输出当票都拒绝。
- [Linux 实装](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49958896660/job/153988938897)：同包非 root，等义当前读取、任务保真、17 拒绝。两边 W06 基线摘要 `3df8cacca1d3ab335dfd7f3c1fbb4ac72f044d3694d78e19d895bf68d67ae544`，公开源摘要 `072b5a84be7e1344c203b47667c9d02a8950c063fdc413acc6ace183c7df97d8`；当前输出绑定实例（不同上下文哈希），不证明跨域持久等价。没有外发或正式计量；旧 R58 外部解析 lane 未在 025 运行。
- [首版 49958560869，Windows 153988231897](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49958560869/job/153988231897)：新 025 SDK 安装见证通过，但未改旧交接见证报 `REVIEW_FAULT_OR_EFFECT_COUNT_WRONG`，故不算 Windows 全安装通过。旧错误未复现、根因未核实。独立静态冷评另识别 TTL 在最终复核中到期仍可能交付；最终仅修这条实际风险与确定性测试，不能说修复有因果解决了旧见证失败。
