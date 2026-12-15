# AEM R2：GitHub 仓库导航

R2 接在已有 AEM R1 制品及回执保管体系之后，只处理公开的仓库导航。原件归档和项目验收不在此工作流中。

- 入口：[AEM repository index](https://github.com/eleancorleone-png/DistillFlow/actions/workflows/aem-repository-index.yml) → Run workflow → main。有写权限的维护者可一键刷新。
- 自动触发：main 更新，以及每天一次的 GitHub Actions 补扫。支线单独提交不保证即时刷新；赶时间时手动运行。不发 Dot 提醒。
- 只抓取 15 条已登记公开分支的 Git 元数据，不执行分支内代码。新增支线需先登记到允许列表；精选文档字节改变会标为待复核，不自动当成确认过的成果。
- 导览顶部的 Chat Instant 区分现行 dev-handoff 入口、生成时实际观察的固定普通文件以及可选的历史树普查；不解析证据载荷或推定验收。只回写 aem/repository-index 的 AEM-INDEX.md 和 repository-index.json。索引与人工维护的首页、原始证据相互独立。内容相同不创建提交。
- 输入失效、分支前移或发布结果不明确时停下，先查看运行日志和输出分支，不自动重放。不对外部强制重置或分支删除作保证。
- 验证：python3 -IB test_github_publish.py（位于本目录）；生成器可使用 --repo-root 和 --output-dir 只读生成，不接收 GitHub 写令牌。

## 上线验证与停用

- [预发布真实运行](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49159486410)：15 个程序检查通过，GitHub 实际写入并回读两个索引文件。预发布写入口已从生产版本移除。
- 若要停用，使用 GitHub Actions 的 Disable workflow；已归档索引和原始提交不会因此被删除。
- 工作流使用标准 GitHub 托管 runner，仅对公开仓库执行。定时补扫可能延迟；长期无活动的公开仓库可能由 GitHub 停止定时任务。固定提交链接仍可读，可通过 Run workflow 主动刷新。