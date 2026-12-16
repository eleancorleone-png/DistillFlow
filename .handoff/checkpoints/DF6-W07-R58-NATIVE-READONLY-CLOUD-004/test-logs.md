# R58 原版云端见证

原版源码 `12204509824ddd79dac4d32fecbc296b570e2a07`。Ubuntu [字节一致复建](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49923627528/job/153868542904)，Windows [最终原生运行](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49924934679/job/153873138734)，attempt 1，固定工具提交 `19532d568d45b49698baeb894fd3e578568c2f30`。运行输出中只摘录判定、退出和相关摘要，不复制临时身份及路径。完整的实际控制台和权限探针在固定作业。

| 运行场景 | 屏显 | 退出 |
|--|--|--:|
| q01-exact | FILES_MATCHED_REVIEW_ONLY | 0 |
| q01-wrong-sid | HOLD_NO_QUALIFICATION | 2 |
| q01-wrong-external-sha | HOLD_NO_QUALIFICATION | 2 |
| q01-wrong-evidence-sha | HOLD_NO_QUALIFICATION | 2 |
| q01-wrong-path | HOLD_NO_QUALIFICATION | 2 |
| r51-archived-pins-missing-evidence | HOLD_NO_QUALIFICATION | 2 |
| r51-synthetic-pins | HOLD_NO_QUALIFICATION | 2 |

普通令牌，无线程仿冒，非提升、管理员组未启用、完整性为 Medium。同一测试身份 17 项读访问成功，写入与删除打开请求被拒；已覆盖目录的删除子项访问拒绝。保留字节、文件标识和 ACL 未变化；清理无失败。

Q01 正例控制台实际摘要：
```text
manifest=2bfc01236473a5c3c75c402901081ab9c3cddc59404b7b5a9f0c2a7be1d9f534
first=ce437598ca85b50566e246ec2dec8abf5ba9f19ed86c266e875da521e66044e7
second=3fdc171c34ef7b9a8477c51d307ca5b4c8a87ba094455e642020d150d6657f00
```
对统一 HOLD 不推断程序内部拒绝分支。R51 的两个均为负例，无历史目录/原件。没有网络流量遥测；stock 不派任务、不联网的边界由固定源码和导入表支持，Runner 下载不是运行产品任务。

## 留存的失败

- [ce2fc774](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49923578172/job/153870458928)：ordinary worker exited 1 without report; fixed exact helper load without granting directory list。
- [bcc0340d](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49923627528/job/153870581605)：ordinary-worker token query errored before ACL / PE; fixed exact scalar token buffer and bounded sizing with Windows error diagnostics。
- [5c996188](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49924376745/job/153871160189)：repeated Zig HTTPS artifact download timed out; same immutable stock reused from two independently checked Linux rebuilds。
