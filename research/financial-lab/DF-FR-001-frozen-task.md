# DF-FR-001：首个真实行情数据资格与成熟引擎选型（冻结任务）

基线：V0.5 `b33b2147d7b9ba003b4c0f6afd462eae202d7dee`，Owner确认 `7c6ee5407a42b5f8bd4a52b29ec511d93493fd35`。独立任务起草、成熟技术席与反证修订均完成；尚无真实下载、执行或验收。

目标：在实际可合法使用的无额外费用资源中，优先建立可审计的真实数据入库基础，不用宏观代理研究冒充市场主线。先固定一个小型、真实、直接采集的非 Binance 市场数据切片。允许后续扩大，但本轮不更换失败样本，不访问交易账户或实时下单端点。

## A. 私有数据资格验证（固定样本）
- 来源 CryptoHFTData（2026-12-19 条款：https://www.cryptohftdata.com/terms ；无账户免费限60文件/min：https://www.cryptohftdata.com/pricing）。许可明确个人内部研究、云端保存、AI推理，禁止重分发及可重建原始资料的产物。直接采集证据：https://www.cryptohftdata.com/docs/wire-format-hyperliquid-futures 。不把提供商声明当法律保证；若发现上游许可、地域/合法性或服务访问明确冲突，立即 HOLD；不通过其他地区身份/代理绕过，不取 Binance 或其镜像。
- 固定市场：Hyperliquid 主 dex BTC 永续；2026-12-01 12:00–13:00 UTC，一个指定小时，选择理由为晚于2026年11月底盘口采集语义修订，不看结果选区间。3个对象：`hyperliquid_futures/2026-12-01/12/BTC_orderbook.parquet`、`BTC_trades.parquet`、`BTC_mark_price.parquet`，同目录；官方提供商 REST 下载路径，以文档 https://www.cryptohftdata.com/docs 为准，只访问下载接口。每对象一次常规请求，不重试/更换日期，不使用密钥；累计文件大小≤64 MiB、私有目录及非公开文件；如超限、返回非 Parquet、任何访问被阻止则保留失败。禁止明文行/价量/逐事件模型输出、公共仓库或公共数据转存；仅保存非可重建的资格统计、文件hash及代码。运行环境须合法、隔离，不开启模型训练或上传原始数据给任何模型。若不满足条件，不下载。
- 程序固定原始字节SHA256和UTC取得时点；验证 Parquet 完整性、必要列类型单位，三文件各非空/标的一致，时点语义、精确有限十进制价/量合法、重复处理与缺口统计。盘口每个 final_update_id 的完整快照原子替换（非原始增量），最多20档每侧，空簿noop例外、小时起始checkpoint时点单列；快照完整性、重复档和交叉簿、无有效快照的区段按UNKNOWN拒绝使用。trade_id非连续，复合唯一键；标记价 event_time为接收时间（毫秒），received_time纳秒，历史交易时间与可知时间分开。资金费率字段只代表当时观察值，不能当已结算记录。两种独立计算核对关键计数及有效性。参照 https://www.cryptohftdata.com/docs/data-gaps-and-corrections 。
- 只验收这一小时的数据入读取与可重放资格，未知段落不能模拟，不能证明无丢包、逐笔撮合、策略收益、真实结算/费用、年度覆盖、M5整体或M6–M9全量通过。官方资金计价依据 https://hyperliquid.gitbook.io/hyperliquid-docs/trading/funding 为 oracle price 而非 mark；本轮不访问交易所 API，不伪造历史实际费率。

## B. 成熟仿真候选（并行独立线）
- 优先评估 NautilusTrader 固定 v2.0.0rc11（RC，非生产），https://github.com/nautechsystems/nautilus_trader/releases/tag/v2.0.0rc11 与固定资金结算源码和文档 https://github.com/nautechsystems/nautilus_trader/blob/v2.0.0rc11/docs/concepts/backtesting/accounts-and-margin.md ；Python版本/依赖、确切许可证、构建及安全公告、冷运行待实测；不把 latest 文档视作1.x能力。官方默认重复流动性、残余/价格代理及标记价资金结算与 Hyperliquid oracle-specific 规则可能不同，实际对照具备高价值。优先单引擎 + 标准进程池；LEAN/Freqtrade/vectorbt 留作必要对照，不默认安装第二套。
- 下一项实际机制工程应先筛选合法现成版本与兼容隔离运行环境、固定依赖，最小合成事件负载用于资金结算、费用、盘口部分成交、风险和失败的独立数值对照，验证通过才使用已合格实际数据。若引擎缺精确场所规则，保持适用范围HOLD，向上游可配置扩展而非自造全引擎。无账户、无API模型费用、无正式发布。

正式验收目标不变；本轮两线以实际取得证据为准，必要时分线HOLD；严禁用安装成功、行情文件存在或源码文档作市场真实性、吞吐或G2验收。
