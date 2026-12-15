# R41 · Q01 单点收尾

**Q01 保持 HOLD；正式验收新增 0。** [固定产品](https://github.com/eleancorleone-png/DistillFlow/tree/192ef0fa6a7359e7172ea19cfa5578972c197325)；R40 回归完整保留。未变更现行契约、阶段门或 Q02/Q03/Q04。未启动 W08，未发付费 API。

- **读窗：** 实现只读的可信本机候选，固定 Windows 文件对象和 SQL 观察窗口；拒绝同字节换库、SQLite 旁文件、WAL、撤权与并发独占写。保持 R40 既有同次回执关联与 UNKNOWN，不声称 G16 原生链接、发送前资格或抗恶意管理员。
- **实跑：** 原机 Ollama qwen3:4b 一次生成。332 B 是逻辑源片段；独立进程接收 1063 B 应用报文；真实供应商报 231 输入、33 输出 Token；**固定任务质量判据未通过**。该链使用 R33 SDK，并不是另一个 DeepSeek 读窗夹具的同次实证。不是独立物理计量或账单。
- **回归/冷审：** 原机 318/318、298 个唯一 ID，R40 的 312 次有效回归全保留；定向与独立复跑 6/6。原生 RT 证据原样继承，本轮无该线运行。
- **下一步：** [待议 Personal 契约](personal-contract-proposal.md)；面向同一次实际读发取得外部保管的合格独立观察与当前授权证据，并由 Owner 明确版本及原物理账本适用性；或保留原生路径、先取得合法同版 q15/q16/G16 和原始观测权威。没有这组验收资格，禁止以工程成功代替正式闭合。

复验：在固定产品的独立长路径 Windows 工作目录运行 `python -B -m unittest discover -s tests -v`；将 TEMP/TMP 指到该目录。公开合成 Ollama 验证只在空项目目录使用已批准且已安装的模型、指定两个本地环回监听及固定工件摘要；`benchmarks/r41_observe_ollama.py` 为证据重现器，不是生产代理，旧 attempt 不重发。锁模型见 [SQLite transaction](https://www.sqlite.org/lang_transaction.html) 与 [isolation](https://www.sqlite.org/isolation.html)。
