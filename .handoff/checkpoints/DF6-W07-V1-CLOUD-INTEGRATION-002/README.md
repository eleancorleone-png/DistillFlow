# 统一云端候选 · DF6-W07-V1-CLOUD-INTEGRATION-002

状态：已交付固定提交的 **可安装、可运行、可回归的 V1 离线预览候选**，不是完整 V1 / W07 正式验收。候选 `f0fb1593e2859dec32df28a3a24c052cdbcb22e8`，包标识 `distillflow-personal-cloud@0.2.0`，归档 SHA-256 `ed369ac437b0c370965a4298701ce3ab9bc1c2dd255bec3dc2d661307a5b9555`。在固定候选的 Git checkout 中执行 `python -B -S tools/build_personal_cloud_bundle.py --output <archive>` 从源重建，按[候选 Quickstart](https://github.com/eleancorleone-png/DistillFlow/blob/f0fb1593e2859dec32df28a3a24c052cdbcb22e8/preview/QUICKSTART.md)用独立取得的归档摘要校验后安装。未发布二进制 release。

| 资产 | 实际集成状态 |
| --- | --- |
| R53、R54 | 已由 R54 运行树继承，包括受保护证据核对及本地撤销逻辑；随候选分发且纳入回归，不冒充已配置真实源。 |
| R56 | Q04 审核、配对账本与 Q01 夹具进入候选运行树；既有 SDK/专用入口，不扩大为默认 launcher 动作。R56 测试两处 SQLite 句柄显式关闭，产品安全逻辑原样。 |
| R57 | 八个固定档案成员摘要按字节核对并复用，受保护的 Q01 路径和拒绝降级覆盖进入同一运行包；现有接口保留，未接真实模型或独立保护端。 |
| R58 / R51 | 采用原固定归档的解析器与双配置 Linux 云端合成检查，每配置 9/9；不是历史原机角色、Windows 独立只读路径或真实授权证明。R51 工程不等待原机，其验证仍按证据性质划界。 |
| FILE / 已安装用户入口 | 用真实 Windows FILE 本地取证接口连接 `prepare → preview`；同一不可变提交构建运行模块和 launcher。摘要错误、无批准、长度错误、工作区重用、错误目录清单摘要均拒绝；不发模型、不应用补丁、不扩大权限。 |
| 历史候选安装器 / 环境 | 原安装器复用；Windows 普通用户实际 init/install/launch，Linux 普通身份安装并启动帮助，Linux 不声称 native FILE。 |

## 剩余卡点，按推进顺序

1. **产品入口（V1）**：新增的安装后路径止于离线预览。优先复用已存在的 PatchTransaction，把一条固定合成编程任务接到展示差异、显式双确认、隔离候选测试和终态回读；不重做截图、归档或工具。
2. **FILE / Q02 工程依赖（可继续云端）**：预览不等于文件采集闭环或任何外部作用前硬边界。独立签发、撤销与受保护回读，原生边界、崩溃后连续性及证据关联仍未在这次验证；做无真实作用的云端用例并保持 fail-closed。不要把本轮拒绝用例当作 Q02 qualification。
3. **Q01 / Q04 证据独立性（与产品回归分开）**：已集成护栏、撤销和核对路径；仍缺候选无法控制的计量/观察，和真实受保护独立终态及可核验的保管、登记和发布路径。云端可做合成功能和原生安全边界检查；不能借测试身份替代真实输入或将历史 UNKNOWN 改成已证。
4. **最终原机清单（不阻工）**：完整 V1 固定后才验证真实常用账号、文件路径/权限、首次安装与重启后继续使用、实际平台支持及真正无法云端等效的保管/观察性质；这轮没有触碰原机，也没有启动 W08、OD02 或正式放行。

[固定运行](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49921090911) · [原始结果摘要](test-logs.md) · [机器回执](integration-receipt.json) · [独立评价](independent-review.md) · [云端范围](owner-cloud-scope.md) · [下轮提示词](next-execution-prompt.md)
