# R29 · 可信状态锚实现与收敛

**B：`IMPLEMENTATION_ADVANCED`。** 新增 FILE 限制性离线复核候选；正常执行的共同回滚问题仍未关闭。26 项工程缺口、正式验收、真实部署和独立资格新增均为 0。

- **A · 原机不是重复检查就绪。** 经许可的 Windows 22631 公共能力查询确认 TPM 通告 NV_Extend、NV_ReadPublic、NV_Certify。限制令牌首跑无法建立 TBS context；复测仅执行 GetCapability，NV 调用 0。实际项目索引、证明密钥、Windows 操作许可及独立恢复域仍未验证。见 [原始查询](./resource-qualification.json)。
- **B · 现有服务。** 核查可见资源、项目和已接入服务后，未发现已具备独立治理并可授权部署的锚。纯远端存储、站点、TLS 或固定仓库不是独立恢复证明。没有创建付费资源或调用合成测试站。
- **C · 交付代码。** [单文件候选](../../model-tools/w07-file-review-r29/file_review_r29.py) 仅通过 stdin 接收合法脱敏元数据投影；给出疑似回滚、范围漂移等复核结果。旧任务显成 NEW，甚至提供看似完整的 COMMITTED，也不会获得许可。显式 commission 在读取 stdin 前拒绝。原机首跑 15、独立 16 项；Codex 追加黑盒审计和直接运行三种情形，首轮空 transcript 被验证器拒绝，修正测试输入后固定源码复验全部通过。各组重叠，不相加。既有 31+24+3 仅继承，未本轮重跑。
- **运行约定。** 只交付 `file_review_r29.py`，用可信 Python 运行 `python -I -S -B file_review_r29.py review` 并向 stdin 传送经过授权的脱敏元数据，不发送业务原件或 live DB。模块头说明 SQL 投影格式，`validation/` 给出可直接用于源码检验的合成示例。所有输出 HOLD/UNKNOWN，状态码 41=有效复核但拒绝，65=无效输入，77=未允许的入口。没有成为正式部署、机器级旧入口禁用或新契约。
- **下一步只剩实际选择。** 保留正常执行：取得受独立管理、不会随应用和见证恢复的项目锚，将它放进 R27 见证端的预约签发之前，再做真实共同恢复与合法新任务正向测试。选择限制性交付：采用前必须解决可信安装、旧入口和回滚降级，接受无正常执行能力，不用它替代冻结验收。三轮聚焦后不再重复排查同机锚。

[受限范围草案](./personal-effect-free-draft.md) · [原机/首败/最终证据](./validation-receipt.json) · [独立冷评及限制](./independent-review.json) · [R28](../DF6-W07-TRUSTED-ANCHOR-QUALIFICATION-AND-CLOSURE-028/README.md)
