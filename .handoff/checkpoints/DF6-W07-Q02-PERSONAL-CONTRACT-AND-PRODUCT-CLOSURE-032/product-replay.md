# Q02 Personal 本机 SDK · 固定产品版

使用固定产品提交中的 `distillflow` 包。正常入口导入 `LocalContext, LocalContextError, LocalEntry, LocalVersion, manifest_sha256`；既有 `FilePersonal/FileInstallation/FileMode` 不变。

1. 由受信本机操作员用既有 FILE 已授权流程保管清单内普通源。只纳入经过明确选择、完整验证且已 DELIVERED 的内容。用 `LocalEntry("pkg/mod.py", LocalVersion.from_delivery(current_receipt), ...)` 显式绑定逻辑标签与版本，不拿标签当实际路径。
2. 固定并独立保留安装 pin、按批准顺序列出的 `tuple(entries)`、以及 `manifest_sha256(pin, entries)`。保留原回执；同一原任务不允许重复绑定。首次和随后重开都传入同一个已保存的摘要，不从已还原或来历不明的库重新生成授权。
3. `with LocalContext.open(files, retained_installation=pin, entries=entries, expected_manifest_sha256=saved_digest) as view:`。这是校验并装载小型捕获上下文，不访问原路径，不调用模型，不写 State。入口最多 8 个 Python 标签，每个当前/可选旧版本不超过 8 KiB。入口调用 FILE 既有库审计，会接触库内其他已交付 BLOB；不是物理读量的上限。
4. `view.find(label=...)`、`view.find(symbol=...)`、`view.find(imported=...)`、`view.diff(label)`；`view.prefetch(label, max_bytes=...)` 仅对已批准的绝对直接导入按预算返回。用 `view.read(label, offset=..., length=..., previous=...)` 做精确有界字节补读。明确关闭后不可再查询，不能回收已交出的字节。不支持运行时绑定、相对/动态/间接依赖推断、非 Python 分析或默认全库发现。
5. 丢结果：仍用原保管回执、同一安装 pin 和已批准清单，只读重开；原始任务不能重试。金丝雀数据、无效凭证、未承认的项目、历史未知状态不被打开或转为新请求。保管库持续可信、未披露一致回拨的限制延续 R31。

`PersonalContext` 是单独的 W06 **隔离合成**项目投影：真实 SQLite CAS/只读对账，但承诺仅为测试项目，**不能授权真实原件**，也不作为正式本机 Q02 路径。历史 ETW、物理 I/O、真实 Token/费用继续独立验收。
