# 066 · 条款 A 独立终评

**PASS（限固定公开合成 W08 未发送包）／CONTINUE。** 八维按现行顺序：9/10/9/9/9/9/9/8。条款 B 不触发。本结论不是 W08、W07 或 V1 正式验收，亦非外部资格或真实项目隔离证明。

## 产品与授权

固定复核对象为独立 C `4ebebf0a78fb41de13b0f7a573e3109fcd496404`、产品 `66429a1a94b1c4367c5fb72b2d3bbd62ac5394e5`，基线 `ccfecd6a62ef6614d8b5e23ffe045c082daaff73`。核对了两个产品文件、受控测试与安装回执。实况有限期、无期限和重启复用同一 `_checked_payload`，不是再加入口。两路固定已经绑定到 W03 操作的来源字节；交付组装器得到独立来源副本。共同检查将原任务、已检查 IR、实际选中读取字节、来源、原操作摘要及实际批准引用形成六字段独立预期，检查完整字段与每字段规范字节，再要求原实际编码器产出完全相同的字节。类型混同也不能过关。核对后实况以原 `current_read()` 检查版本、ACL、资格与期限，重启以原 `check_read()` 经 keeper、ACL 和票据截止后直接返回，无后置组装、重读或回退。原无选件路径不受影响；遇不符整包拒绝，不恢复已耗票据、不重放，不把已交付结果追溯为可撤回。

## 固定运行证据

[首跑 50255718600](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50255718600/attempts/1) 五项通过，0.58.0 安装包 87 件、1,005,354 B，SHA-256 `2c684ecc634a8d5bd7b87f9f8db671d78d218686de27afe930cb228186c9a231`。Windows [728 通过](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50255718600/job/155001641084)，Linux [575 通过、153 平台跳过](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50255718600/job/155001640973)。[Windows 普通用户安装与实际 Firefox](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50255718600/job/155003987903) 及 [Linux 非 root](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50255718600/job/155001640607) 均保留正常读取，并实证有限期／无期限编码不符均整包扣留；每个受控实况对照计一次 W03 票据消耗、一次选中 TurnStore 加载，绝不是系统物理 IO 计数。重启对照报告在最后 keeper 检查前已经扣留不符字节；正常路由仍经过最后检查，原撤销、到期、停止、错误备份、当前性与 UNKNOWN 拒绝项保留。受控字段表属于防御单测，不是生产利用、真实泄漏或跨项目验证。固定真实浏览器 064 留存通过；[Linux 035 原同次中继](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50255718600/job/155012926637) 仍仅 1799 B，未为 066 新增传输。

## 工程效率与边界

本轮推送前核对现有分支条件、受影响调用及构建器／Firefox 同为 0.58.0，未重现 065 的旧标签错误，也未丢失五项旧门槛。确实只用一个终态全绿跑次；这不能证明前置核对单独因果或长期提速。按日志首末 Windows 安装工作约 17 分 28 秒、Linux 约 4 分 24 秒，Windows 仍是关键路径，和 062、064、065 的有限样本不能推断耗时持续上升。建议把声明一致性核对作为正常接线的短动作，而非新增预检任务或削减既有门槛。

保留 041 `LOCAL_HOLD_NO_EXEC_DATA_EVALUATOR_PREREQUISITE`、053 `LOCAL_HOLD_NO_ELIGIBLE_INSTALLED_W04_CANDIDATE_CONSUMER`。不新增发布、运行或权限，未接真实用户／受保护资料、真实模型／网络、原机或支出；不升级真实信任根、独立保管和 keeper 回滚结论。
