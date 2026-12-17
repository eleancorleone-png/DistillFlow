# DF6-W12-SELECTED-HANDOFF-PROGRESS-015 · 双平台安装与固定日志

最终 [run 49937766386](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49937766386) attempt 1 共 4 项绿，同包 SHA-256 `a22d7383a719c28c2363ae0c0f64feafcab4aad7445217d0d5d75bb491d14f0d`，产品 `8520e601ff3c61ce69c53e64fe79b8dc058624e1`。

- [Windows 普通用户安装与 SDK](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49937766386/job/153917815563)：临时 SID 匹配，普通组、非管理员/非提升；[Linux 非 root 安装与 SDK](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49937766386/job/153917598823)：同包、同投影结果。已暂停、已领用但未产出结果、合成续接已记录三态各读两次；只允许固定输出键。13 个负例统一不可用，意外工程故障保留独立类别。读取不调用 W05 路由/评估，无持久 DB/WAL/watermark 变化；未将已有不持久拒绝审计写成零审计。
- [Windows 507](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49937766386/job/153917599089)；[Linux 363 实过 + 144 平台跳过](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49937766386/job/153917599145)。旧 W12 SQL 只读元数据，选中路径读精确历史/公开源；未证明合并 revision 的原子快照。
- [首轮 49937559194](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49937559194) 亦绿，但独立冷审对源码追踪发现原结果校验只覆盖部分字段，不能把绿灯等同于正确。一致目录中缺失 route receipt 的截断记录成为实装回归，新版统归不可用；claim 与阶段端点绑定、结果绑定所涉字段和固定 echo，回执只查格式，不证明独立来源。
