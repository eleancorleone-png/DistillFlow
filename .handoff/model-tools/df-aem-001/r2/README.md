# AEM R2：GitHub 仓库导航

R2 接在已有 AEM R1 制品及回执保管体系之后，只处理公开的仓库导航。原件归档和项目验收不在此工作流中。

- 入口：[AEM repository index](https://github.com/eleancorleone-png/DistillFlow/actions/workflows/aem-repository-index.yml) → Run workflow → main。有写权限的维护者可一键刷新。
- 自动触发：main 更新，以及每天一次的 GitHub Actions 补扫。支线单独提交不保证即时刷新；赶时间时手动运行。不发 Dot 提醒。
- 只抓取 8 条已登记公开分支的 Git 元数据，不执行分支内代码。新增支线需先登记到允许列表；精选文档字节改变会标为待复核，不自动当成确认过的成果。
- 只回写 aem/repository-index 的 AEM-INDEX.md 和 repository-index.json。索引与人工维护的首页、原始证据相互独立。内容相同不创建提交。
- 输入失效、分支前移或发布结果不明确时停下，先查看运行日志和输出分支，不自动重放。不对外部强制重置或分支删除作保证。
- 验证：python3 -IB test_github_publish.py（位于本目录）；生成器可使用 --repo-root 和 --output-dir 只读生成，不接收 GitHub 写令牌。
