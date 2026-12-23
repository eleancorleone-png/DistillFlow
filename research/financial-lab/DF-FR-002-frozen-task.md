# DF-FR-002 冻结任务：合法行情入口与资金费率场所差异

继承001固定回执 5571d976e3268ee6c823f6f0424ebf8dbcb586b6 blob747b3cbb9b36d3bf1d419dcf46ef3bf8f874d231。独立起草和修订通过；A/B独立，不重复001已通过项，不因外部访问阻塞全局工作。无费用、账户或真实交易。

A：保持原样本，BTC Hyperliquid 永续 2026-12-01 12UTC 三个文件，明确采用提供商官方稳定路径 https://api.cryptohftdata.com/v1/download?file=... （https://www.cryptohftdata.com/docs/rest-introduction）；原001旧兼容路径拒绝未知跨域、0B保留。本轮仅提交一次新正式路径任务，不跟随未知或未验证重定向，不改身份/地区/权限。每对象一次请求，收到未知访问限制停止，不更换样本，不使用代理绕过、账号密钥或云费用。总原始/部分体≤64MiB，目录0700/文件0600；预先合成验证程序入库/拒绝（Parquet类型、固定字节、非空、时间单位、时点、有效快照、交易键、mark与oracle/current funding等），再处理实际数据；按文件逐项记录状态，解压≤512MiB/文件≤2M行。私有原始数据不输出价格、数量和原行到模型/公共归档、不用于训练；只保留不重建原数据的计数/摘要。独立参考实现、同一固定字节对照；完整三份合规才 DATA_QUALIFIED 限定此1小时；无已结算率和同时点oracle证据则实际资金费率HOLD。不能达到逐项保留数据HOLD。

B：沿用001 rc11哈希锁，无需重复安装。独立冻结合成条件 q=±0.100、entry=1000、手续费0.10、mark=1100、独立目标oracle=900、r=±0.001。wallet pre=9999.90；Hyperliquid官网 https://hyperliquid.gitbook.io/hyperliquid-docs/trading/funding 按oracle及小时结算，独立纯Decimal账本 oracle 同号9999.81、异号9999.99；现成引擎通用mark同号9999.79、异号10000.01。两条计算分开，UPNL不纳入wallet。四象限实际全新引擎、独立统计结算前、边界与结算后、空持仓及后入场不追计，等量反向费用净和应为0；如接口不能在确切边界观测或生产同时间事件排序未知，明确UNKNOWN，仅使用无歧义前后事件，不能凭估算通过。若无独立oracle接口/按mark结算，记录ADAPTER_REQUIRED/HOLD，不把外部公式当已接入。缺/陈旧/未来真实数据不伪造替代，精度、强平、部分成交、真实费率/现实交易及M1–M9全量未验。B新差异和负控可独立成立，待确认源/能力再做实际适配与有限深度。
