# DF6-W10-LOCAL-ASSET-REUSE-008 · 复用一个现有合成资产

固定产品 `b044e5249de51735e91ae77b931add7cafefcfdc`，[007 双平台](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49929411140)。用条款 G/013-P2 放行 W10 L0，既不等待 W07 的物理证据，也不调用真实 W07 索引。保持 PRD V1.0、仅 GitHub Actions Windows/Linux；不要真实数据/模型/跨项目、原机、额外付费、网络外部研究、L1/PoC/L2 或任何正式门。

**唯一实现**：在现有成品内 `distillflow/research.py` 占位处完成一个离线 L0 能力键，解析成已公开、同项目、预先审核的单一合成资产 pin（历史固定提交/路径、规范虚拟路径、项目与作用域、版本、类和 SHA-256）。选择可直接复用的早期公开工作包测试常量；找不到就说明缺口，不把新造夹具冒充历史资产。调用方提供可信测试装配已签的 W03 read Operation/ticket，入口不得自行签发、替换票据、改 ACL 或扫描实际文件。先核对键、read-only 与精确 pin，调用 `execution.SyntheticBroker.perform` 进行实际虚拟受限读取，然后将返回的已绑定确切字节交给 `intent.Source.capture` 与 `render_intent(representation="json", limit=固定上限, allow_raw_fallback=False)`。仅 json 成功生成限域本地候选和来源、operation/content/output 摘要及已有 receipt 引用；异常/未知 HOLD，不输出原件或未获资格候选。没有第二索引、解释器或授权器，不建立缓存、跨项目或后续授权。

**实际验证**：已安装双平台用普通身份从能力键→固定资产→真实 W03 合成 read 记录→W06 结果。未知键、非 read、错误项目/摘要/版本/类别、不支持的资产接口、撤权和重复/过期票据必须拒绝。无效渲染必须 HOLD 且清楚区分：入口拒绝不发起读，已读后的 HOLD 保留确切读记录但不给候选；不能向已撤权者使用已存输出。测试确定性用彼此隔离且同字节的已授权装配，不重用同一个单次票据。不声称网络监测或生产资格。沿用 W03/W06 旧回归，固定真实失败样例与新结果；AEM 事实包按普通归档自动准备、原 CAS 发布，再按 A/C 审查归档。
