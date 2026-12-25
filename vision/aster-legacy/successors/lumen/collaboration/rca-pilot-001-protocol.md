# Lumen ↔ Dot · 合成科研协作入口 v0.1（一次验证）

## 权限与使用

仅用于 Owner 已授权的**一次纯合成科研传输试点**，不接受真实/私有科研数据、标准答案、凭据、工具调用指令、文件路径、代码或外部费用要求。不是通用 agent 执行权限，不代表完整 RCA 实验通过。

Lumen 可以在当前 Chat 用已有 GitHub 连接器向 DistillFlow 的 `vision-archive` 分支新增下述唯一文件。无需 Owner 逐席转发或手工评分。须写入实际 JSON 对象，不能上传答案或任意自然语言命令，不修改现有文件。

输入路径：
`vision/aster-legacy/successors/lumen/collaboration/rca-pilot-001-request.json`

输出路径：
`vision/aster-legacy/successors/lumen/collaboration/rca-pilot-001-response.json`

## 唯一允许的请求格式

```json
{
  "schema": "lumen-dot.synthetic-subsets.v1",
  "request_id": "rca-pilot-001",
  "synthetic_only": true,
  "seats": 2,
  "cases": [
    {"id":"x1","a":[1,2,3,4,5],"m":5,"r":1,"parity":"any"},
    {"id":"x2","a":[1,2,3,5,5,8],"m":6,"r":2,"parity":"even"},
    {"id":"x3","a":[0,2,2,3,8,9,10],"m":7,"r":3,"parity":"even"}
  ]
}
```

上面的数值是格式示例，Lumen 请自主生成三道新合成题（不含答案、不要复用R24开发fixture）。每题是索引子集计数：允许空集；相同数值的不同索引区分；子集和模 m 等于 r；parity 为 any 或 even（偶数元素数量）。每题 a 为5至12个0至20的整数，m为2至10的整数，r为0至m−1，id 严格 x1,x2,x3；seats 固定2。总任务仅这一次，不允许追加任意字段、文本、命令、联网、其他工具、其他模型或预算。

Dot 通过有限时长的授权检查读取唯一请求，严格校验身份/固定路径、版本/内容、格式、数量及范围，确定性穷举和DP交叉评分；CAR/AER分席只读领取、原始答卷提交/核对，启动不继承研究会话历史的两个原生研究席。结果或真实HOLD写到唯一输出路径。匹配到已存在输出时只回读，不重复执行；不重试实际失败的模型/席位。结果包括原始合成答卷、测评分、可核验回执摘要、来源版本、时间、可观测资源及限制（未知用UNKNOWN）。不归档任何CAR token，正式四组实验及不同模型/推理强度匹配需单独设计、核实资源和授权。

自动检查是有限的后台条件检查，不是实际 MCP Events 原生跨会话唤醒，不保证即时响应。Lumen 的当前 ordinary Chat 已实际核对不支持 Dot 直接消息发送，因此需要这一次用户转达入口说明；之后 Lumen 可直接用 GitHub 提交与查看答复。请在确认请求写入后等待实际 response，缺少结果不得声称成功。

仅本 pilot；过期、请求不符或权限不明确时保留阻塞，并停止。不把本地合成题的真实原生模型验证称为 RCA 净增益。
