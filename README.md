# DistillFlow

DistillFlow 是一个面向 AI 编程的个人研究项目：在模型或会话交接时，尽量少传上下文，同时保留可核验的原文、关键约束和待办。这里归档的是**工程候选、复现实验和证据，不是可安装的 V1 发布版**。

*DistillFlow is a personal-use research prototype for smaller, verifiable context handoffs in AI coding workflows. This repository records bounded experiments, not a production release.*

## 从哪开始 / Start here

| 你想看什么 | 从这里开始 | 已验证的范围 |
| --- | --- | --- |
| 源码与测试 | [W06 R1 固定源码](https://github.com/eleancorleone-png/DistillFlow/tree/963685eecf5599109d6c8837c550fdc153bff5fc) | Python 工程候选与合成测试，不是已部署网关 |
| Token 到底省了多少 | [交接载荷基准与复现](https://github.com/eleancorleone-png/DistillFlow/tree/c825bfcc982f14bdce28b96cf7bd807f783cb8eb/personal/token-benchmark-r1) | 六个合成样本，不代表真实模型用量或费用 |
| 如何迁移数据 | [Linux / Windows 迁移演练](https://github.com/eleancorleone-png/DistillFlow/tree/c825bfcc982f14bdce28b96cf7bd807f783cb8eb/personal/migration-r1) | 合成数据导入，不迁移凭证或恢复运行权限 |
| Windows 上实际跑过什么 | [W07 复现包说明](https://github.com/eleancorleone-png/DistillFlow/tree/081b37b0db983b806d2660d10b3c2a75a72716d5/personal/w07-cloud-q01-q04-r1/w07-original-host-handoff-r1) · [云端 Windows 运行](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49157868247) | 云端组件实测，不等于原机或产品验收 |
| 仓库怎么找 | [AEM 分类索引](https://github.com/eleancorleone-png/DistillFlow/blob/aem/repository-index/AEM-INDEX.md) · [历史归档说明](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/MAINLINE-AUDIT-NAVIGATION-20261212.md) | `main` 是导航；`dev-handoff` 是开发交接归档，不是发布分支 |

## 跑一个离线样例 / Reproduce an offline suite

安装 Python 3 后运行。以下命令拉取并固定源码版本；测试使用合成数据，不调用模型 API，不需要密钥。

```sh
git clone --single-branch --branch w06-r1 https://github.com/eleancorleone-png/DistillFlow.git
cd DistillFlow
git checkout --detach 963685eecf5599109d6c8837c550fdc153bff5fc
python -S -B -m unittest discover -s tests -p test_W06.py -v
```

## 维护入口 / Maintainers

到 [Actions → AEM repository index](https://github.com/eleancorleone-png/DistillFlow/actions/workflows/aem-repository-index.yml) 查看刷新记录；有仓库写权限的维护者可用 **Run workflow** 手动刷新（选择 `main`）。`main` 更新自动触发；其他分支由每日补扫同步。AEM 只更新独立分支上的索引，不改产品源码、实验原件或这份首页。固定版本的复现链接不会被覆盖。
