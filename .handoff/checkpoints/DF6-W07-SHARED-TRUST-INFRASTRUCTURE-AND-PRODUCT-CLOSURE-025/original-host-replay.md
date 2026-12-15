# R25 原机隔离重建与审核

DEV `cddeebd35eace168aa3a3255d979c13ab67ef0bd`（树 `d818fd92b6d842120d3acdc10b7f5aacecabe019`），FILE `59defaabbf2af4cf7be4f9e0fadc4841b6a16c66`（树 `cb8fc612fa3d8edc29f3441a8a421cab9df184f1`），W06 `963685eecf5599109d6c8837c550fdc153bff5fc`（树 `3e1853c615883903cfbd83a430e933c801635596`）。固定清单 LF SHA-256 `52e5fbd42aac0ddd09c99e65f829f792efb0ceb0b161b4633eef2865e1a5eef1`，209 DEV + 65 FILE；旧 264 项摘要原样保留。

在干净隔离目录并排放两套 exact Git 检出 `dev/` 和 `file/` 以及本归档 `offline-replay/`。Windows x64 Visual Studio 2022 x64 Developer Shell、x64 CPython 3.11、PowerShell 7.3+、Node。复用 R18 官方 libsodium ZIP `0bb510c1bc3dbcd2212f4be348ca97fc94f258658f5a40ec462b1fa8500ecb4b` 与 x64 DLL `cf020c31eb50f0979b040e2711adc59a50ac1a4873ab6bbae44e3f0a1869c5e9`，不下载额外运行库或安装正式身份。TEMP、TMP、TMPDIR 只在本测试进程内指向已有可写的规范 ASCII 本地路径；禁止短别名、共享/重定向路径及生产原件。框架保留原 FILE 内层清单，新 FILE 源只在外层冻结。

    python -B -I -S offline-replay/test_replay_guards_r25.py
    python -B -I -S offline-replay/replay_r25.py "<fixed W06 checkout>" "<fixed R18 ZIP>" > synthetic-receipt.json
    python -B -I -S offline-replay/verify_combined_r25.py synthetic-receipt.json "<R24 fixed combined-final.json>" offline-replay/sources.json offline-replay/expected-witnesses-r25.json

使用未经修改的 [R24 最终回执](https://github.com/eleancorleone-png/DistillFlow/blob/bc675ffbdd28847712b0a21fb5380a54e560b89c/.handoff/checkpoints/DF6-W07-CRITICAL-DEPENDENCY-CLOSURE-AND-PRODUCT-COMMISSIONING-024/combined-final.json)。独立校验器固定 31 + 13 个历史组、四个新增见证以及 Q04 无桩负链仍不得加载；构建物哈希与本次固定回执绑定，不以在其他机器得到相同工件字节作为验收判据。真实接入顺序和剩余外部条件见 [共同信任边界](./trust-and-resume.md)。
