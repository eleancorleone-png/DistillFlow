# DistillFlow W07 个人版 · 云端主线整合

[四线状态](evidence.json) · [冷审记录](cold-review.json) · [原机入口](handoff/START-HERE.md)

这不是部署包或验收结论。原始 PRD、D1/D2 和原机执行范围不变。Windows
云端的组件运行仅证明冻结的测试边界，不证明原机角色、授权、观察或保管资格。

- Q01 [只读组件](q01/README.md)：从 Windows SQLite VFS 获得实际文件句柄，核对当前连接打开实例。原登记和真实 authority 端口不接入平台夹具。
- Q02 [来源准入](q02/README.md)：不重复同对象、云端回调和 SDK 现有试验；保持源范围 HOLD。
- Q03 [只读分类](q03/README.md) 与 [RT ABI 取证](q03-rt-zero-input/README.md)：区分报告的增量、有效观察与失证；FILE、RT 正向丢失均未证实。
- Q04 [冻结 EOF 组件](q04-overlapped-native/README.md)：原样接入 Windows 测试，不替代五个生产端口。

从对应冻结提交的 Windows MSVC x64 开发环境可复现实验。具体命令由
[构建工作流](../../.github/workflows/)固定。原机只读进场从工作包根目录
`py -3 -IB Verify-Workpack.py` 开始；该命令只核对解压文件，无原机探针、
无授权与采集，也不会启动任何原实例。工作包在私人交接中提供。
