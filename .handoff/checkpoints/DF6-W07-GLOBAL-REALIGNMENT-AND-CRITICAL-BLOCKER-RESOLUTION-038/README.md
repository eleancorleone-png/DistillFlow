# R38 · W07 全局校准与逻辑读/发证据

[固定产品](https://github.com/eleancorleone-png/DistillFlow/tree/edcacd1edc0bebe4a7519aa1604a90a5097b5b69)；[STATE 内 DF-GLOBAL-STATE-001](../../STATE.json#global_state)。按唯一 PRD V1.0 和 013-P1 建立 W01–W14 依赖与状态索引。W07 主责 FR-05 和 DEV-01，支持 FR-04；通用测试沙箱与正式发布不作为当前 W07 的前置。E03 依赖 W07＋W11，不倒置为本轮准入条件。

- [正式只读入口](https://github.com/eleancorleone-png/DistillFlow/blob/edcacd1edc0bebe4a7519aa1604a90a5097b5b69/R38_CONTEXT_EVIDENCE.md)把源片段、UTF-8 请求正文半开区间和既有供应商回执绑定。明确指定根才逐一核对已选当前文件；同长度漂移为 HOLD，但不改写历史证据。只聚合明确范围的尝试，重复供应商 ID、缺失和未决不当作完整或零。
- [原机用 R37 真实留存样例验证](./evidence/r37-native-verification.json)：179 源字节与内层 prompt [40,219) 逐字一致，240 输入＋127 输出＝367 Token（101 推理已在输出内）；现源匹配。另一个同长度漂移副本进入 HOLD，原件和账本未变。本轮发出 **0** 次请求，[最终两份结果逐字一致](./evidence/final-byte-replay-proof.json)。没有独立物理计量或实际账单。
- 原机 [288/288 次执行](./evidence/windows-final.txt)，268 个唯一 ID，历史 269 次无遗漏。首轮两项 R34 历史 SHA 测试失败，恢复两份旧源码、改在证据层核坐标后通过；重叠区间早期类型问题也已修复。独立冷审 21/21，87.5/100，CONTINUE。
- **限定工程证据通过；W07 无正式门新增关闭。** 旧 Q01/RT/Q04、同任务跨轮复用、当前授权/版本变化、最小补读、适用独立物理与终验仍待解决；不改 FILE/Q02/R33–R37 已验收限定范围。W07 和 W08–W14 总体仍未推出 V1。下一步优先实际接入跨轮复用和授权失效，再独立复核 W07；无自动启动。

E.14/E.15 简评：用全局依赖否决顺势扩建 R37 的推荐很有效。可进一步把产品局部、W07 正式与 E03 最终三个阶段所需证据写清。
