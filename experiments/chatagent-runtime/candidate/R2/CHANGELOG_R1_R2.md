# CAR-INIT-001 R1→R2 最小变更清单
仅 CAR-IR002-01；CAR-IR001-06/07 的关联发布条件同步，不重开其余六项静态整改。
- 最高优先级共同硬门和安全硬门；确认安全失败全局 HOLD（保守选择）；仅功能失败或未知资格的未选轨须证明隔离、剩余安全与无共享影响。
- 27 种唯一条件候选；A 基础缺证而 B 合格仅可申请 B 标签，不能替代 A；所有部分候选需 Owner 独立范围变更。
- 保留 A01/A21 原 oracle、负例、证据类别、实验种子；新增发布语义及引用。
- P1 文档检查，正式实验全部 not_run。IR-002 完整正文从 Owner 转发读取；未取得原始文件字节，附摘录，IR-003 必须核验完整原回执。
- CAR-IR002-EVIDENCE-01 未验证，0 正式关闭，P2 未授权。

## 修改的既有文件（R1_R2.patch，manifest 自引用除外）
- 00_README.md
- 01_CHARTER_PRD.md
- 02_ROADMAP.md
- 05_ACCEPTANCE.json
- FINDING_CLOSURE.json
- NEXT_TASK.json
- OWNER_DECISION.json
- STATE.json

## 新增证据文件（完整内容随 R2 提供）
- IR002_SOURCE_EXTRACT.json
- R1_R2.patch
- RELEASE_WITNESSES_R2.json
- STATIC_CHECKS_R2.json
- CHANGELOG_R1_R2.md（本文件）

## 保持原字节文件
- 03_RESEARCH.md
- 04_ARCHITECTURE.md
- 06_WORK_PACKAGES.json
- 07_GOVERNANCE.md
- 08_RECEIPT_TEMPLATE.json
- CAR-P1-PRD-IR-001.json
- CHANGELOG_R0_R1.md
- HISTORICAL_CONSTRAINTS.json
- R0_R1.patch
- STATIC_CHECKS.json
