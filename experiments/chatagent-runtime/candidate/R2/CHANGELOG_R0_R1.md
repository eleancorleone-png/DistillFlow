# R0 → R1 最小变更清单
仅文档、需求与追踪、状态及交接。独立原件 CAR-P1-PRD-IR-001.json 为依据，不使用同对话八项发现替代。

| 发现 | 变更 |
|---|---|
| CAR-IR001-01 | 能力通过、拒绝通过与产品放行未彻底分离：01_CHARTER_PRD.md#轨道与发布；02_ROADMAP.md#R1 逐轨真值表；05_ACCEPTANCE.json#CAR-A-01/09/12/21 |
| CAR-IR001-02 | 零额外支出与平台资格必须是可失败关闭的派发前条件：01_CHARTER_PRD.md#派发前授权和费用；03_RESEARCH.md#R1 研究约束；05_ACCEPTANCE.json#CAR-A-02/03/04/22 |
| CAR-IR001-03 | Windows权限隔离的最低安全合同不够明确：01_CHARTER_PRD.md#安全、传输和恢复；06_WORK_PACKAGES.json#W04/W06/W11/W12.r1_security_scope；05_ACCEPTANCE.json#CAR-A-09/13/14/25 |
| CAR-IR001-04 | 历史冻结反例及恢复/传输契约未形成强制继承门：HISTORICAL_CONSTRAINTS.json#known_constraints/w02_original_findings；01_CHARTER_PRD.md#安全、传输和恢复；05_ACCEPTANCE.json#CAR-A-10/11/16/25；03_RESEARCH.md#R01 |
| CAR-IR001-05 | 自主推进、独立复审与有限整改缺少足够明确的权限判定：07_GOVERNANCE.md#R1 强制治理补充；01_CHARTER_PRD.md#自主与独立；05_ACCEPTANCE.json#CAR-A-12/17/18/21/22 |
| CAR-IR001-06 | 数量及引用正确，但关键断言的语义覆盖不完整：05_ACCEPTANCE.json#assertions.semantic_coverage/experiments/rules；06_WORK_PACKAGES.json#W15/W16；01_CHARTER_PRD.md#CAR-R-04/07 |
| CAR-IR001-07 | MVP与V1发布门及Owner决策持久绑定不明确：OWNER_DECISION.json；STATE.json；NEXT_TASK.json；01_CHARTER_PRD.md#优先级/基线；02_ROADMAP.md#R1 逐轨真值表 |

- 修改原文件（不含清单）：00_README.md、01_CHARTER_PRD.md、02_ROADMAP.md、03_RESEARCH.md、04_ARCHITECTURE.md、05_ACCEPTANCE.json、06_WORK_PACKAGES.json、07_GOVERNANCE.md、NEXT_TASK.json、STATE.json
- 原样保留：08_RECEIPT_TEMPLATE.json
- R0_R1.patch 覆盖原有文件文本差异；新文件由清单及本变更记录列明。
- 新增：OWNER_DECISION.json、历史约束索引、原样独立回执、关闭映射、变更清单、patch、静态检查。
- 26/26/52/16 保持；R04→W15 新增 1 条双向边，原 75 条保留为 76；DAG 不变。
- A01/A02 非阻塞建议保留原件，未独立整改。P1 未冻结，P2 未授权，52 项试验未运行。
