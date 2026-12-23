# DF-COMB-038：真实需求驱动的公共论文与开源项目候选发现（C13定稿）

Owner 2026-12-24明确要求 DistillFlow 与金融实验室按正式工作流并行。真实消费目标：DF-FR 首版高精度永续回测、订单簿模拟、资金/交易成本研究。C25 PARTIAL，C24B 已验手工选择技能，不冒充自动发现；现有工作台和原生工具能复用则复用，成熟公开索引执行搜索，不建设搜索引擎或引入额外大框架。独立起草、技术选型与修订均完成，用户不需要再次逐项批准。仅公共通用查询、无付费、无凭据/账户或私有内容，禁止自动安装/执行候选、全文抓取、发布或扩大授权。

## 冻结输入与资源
- GitHub 官方匿名 REST https://docs.github.com/en/rest/search/search ：`backtest orderbook perpetual in:name,description,readme is:public`、`backtesting crypto order book in:name,description,readme is:public`，/search/repositories?per_page=20&page=1。
- Crossref https://www.crossref.org/documentation/retrieve-metadata/rest-api/ ：`perpetual futures funding rate transaction costs backtesting`、`limit order book event driven simulation trading costs`，/works query.bibliographic, rows=20, select=DOI,title,URL,published,type,license,updated-by。不拿摘要、全文、作者联系方式。不使用用户邮箱。若字段不受支持保留失败，不静默改参数。
- 4次串行真实 GET，最多2次候选身份独立回读（每源1次），不重试/换身份/绕过访问限制，限时限字节、验证HTTPS和主机，不跟随未知跨域跳转。记录请求来源/结果状态、UTC、规范化查询及参数、HTTP状态/限流、不完整或分页边界、响应字节/hash与固定原响应；失败不当成零命中，429等停止对应源。保留实际样本范围，不追求覆盖整个互联网。

## 处理、独立复核与判据
- 标准库薄适配官方 API，代码将固定响应离线转换为结构化候选。不执行外部指令，不请求候选链接以外数据。GitHub 公开private=false，repo numeric id 去重；Crossref规范小写 DOI 去重，不按标题误合并，保持每项 query 归属。标记身份冲突、字段错误、archived、fork、日期/维护状态、license UNKNOWN/NOASSERTION、普通更新和明确撤稿；license字段不是合法使用或全文开源证明。无明确撤稿证据则 UNKNOWN；分开呈现筛选排除原因及暂留待核验。
- 固定关键词（backtest/backtesting, perpetual, funding, orderbook, order book, transaction cost, slippage, simulation, market microstructure, execution, trading）不区分大小写，词边界/短语归一化，日期阈值2024-01-01仅作为筛选信号；分数只表示词匹配与元数据适用优先级而非学术或项目质量，不用星数和引用证明成熟。身份作为稳定平手；每源前5项及被拒绝项计数与完整可审计理由，引用精确 DOI/GitHub 官方URL。独立模型只对实际任务判断选取/拒绝/进一步调查（最多3个），查真实源码/论文许可证另行核实；不自动实施策略。
- 真实成功：两源各至少一次成功且有非空可复核候选、每源一项实际独立元数据回读验证身份，实际金融实验室选型采用/有依据排除候选，且固定原响应重复离线结果字节一致。负控含重复DOI/仓库ID、重名、日期/Unicode、缺失/NOASSERTION、archived/fork、明确撤稿/普通更新、非JSON/错误/空/截断/incomplete、恶意URL/指令；失败记录区分 COMPONENT_PASS 与 SCOPED_LIVE_PASS，不用合成/手选代替实际检索。独立冷评检查来源和样本判据、实际消费。八维真实自评及冷评（需求、继承、语义、来源、稳健、可复现、资源、边界），保留未知和失败；不声称全自动搜索/许可裁定/创新/G2。

候选补充只在真实需求时纳入：OpenAlex/PyAlex、ASReview主动文献筛选、Zotero文献整理、PaperQA2全文证据RAG（模型/嵌入成本不在本轮），现阶段不装。金融实验室002独立继续，不等待038全验收。
