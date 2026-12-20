# 工作流生命周期 · DF-WORKFLOW-CLOSURE-001

克隆时 274 个远端分支快照，按路径与 Git blob 去重。来自 git for-each-ref、逐提交 git ls-tree -r 与 git cat-file blob，PyYAML BaseLoader 解析 on。路径相同的不同版本分别计数。每个文件保留一份代表提交，具体分支和路径过滤以原 YAML 为准。此处是维护分类，不能由触发声明推断运行结果。

| 分类 | 文件数 | 版本数 |
|---|---:|---:|
| 一次性验证 | 16 | 17 |
| 产品主线 | 6 | 105 |
| 历史兼容 | 44 | 44 |
| 已被替代 | 1 | 1 |
| 核心基础设施 | 2 | 2 |
| 独立实验 | 30 | 34 |

- 保留 Windows/Linux 主线矩阵与 main 索引。dev-handoff 只有归档准备器，复用其并发取消、仅分支路径触发、派生文件排除和只读权限。在导出前核验双文件。work/aem-refresh-v1 是试验入口，常规归档已使用 dev-handoff。
- 历史兼容、已替代和已结束的一次性验证在维护上冻结。不向这些分支追加提交，不复建分支、不重跑。未更改 GitHub 启用状态，原触发器仍存在。独立实验按证据需求保留。后续同类验证优先复用已有矩阵、精确路径过滤与一次性保护。
- 137 是活跃研发线，排除在冻结操作之外。原始 8b841678 的见证 YAML 53e6d189e56de7b22ecf54f2655a7300c88fc2d2 已被 f63eaccd 的诊断版替代。136 的无路径过滤 push 在源码提交触发守卫作业，之后才有实际作业。禁止为调整触发器直接写回这些分支。

## 路径清单

相对 .github/workflows/。代表提交可用于 git show。

| YAML | 分类 | 版本数 | 触发事件并集 | 代表提交 |
|---|---|---:|---|---|
| aem-archive-prepare.yml | 核心基础设施 | 1 | push | 22110d5b78bf1bc638db7d46772b5098c9e6483d |
| aem-refresh-v1.yml | 已被替代 | 1 | push | d8d9ab58c67b5f450c3bd63282cb4c69cd5c72e7 |
| aem-repository-index.yml | 核心基础设施 | 1 | push, schedule, workflow_dispatch | 761e94511082a34fda2d1501cd2a4b7b9243ebd5 |
| df-personal-migration-r1.yml | 历史兼容 | 1 | push | c825bfcc982f14bdce28b96cf7bd807f783cb8eb |
| df-personal-q01-candidate-r2.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q01-cloud-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q01-joined-r3.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q01-journal-transport-windows-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q01-journal-windows-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q01-terminal-object-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q02-buffer-transfer-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q02-cloud-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q02-correlation-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q02-custody-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q02-kernel-metadata-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q02-kernel-schema-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q02-readiness-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q02-sdk-parity-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q03-cloud-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q03-file-across-stop-cloud-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q03-file-across-stop-cloud-r2.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q03-file-held-cloud-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q03-rt-cloud-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q03-rt-loss-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q03-rt-notices-abi-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q03-rt-order-abi-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q03-rt-order-cloud-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q03-rt-terminal-observer-cloud-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q04-aux-env-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q04-aux-file-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q04-cloud-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q04-dual-live-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q04-ekw-identity-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q04-ekw-identity-r2.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q04-ekw-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q04-held-acl-win-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q04-holder-restart-win-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q04-live-origin-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q04-pipe-eof-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q04-test-lease-win-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q04-w-primary-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-q04-worker-restart-win-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-w07-workpack-verifier-r1.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| df-personal-w07-workpack-verifier-r2.yml | 历史兼容 | 1 | push | 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f |
| identity-only.yml | 独立实验 | 1 | push | c482d28db70a8cd19bcf31910afb374c4a1fa8d9 |
| mita-cloud-windows-broker-r1.yml | 独立实验 | 1 | push | 5cf6ed6fedb54e350438da8a4e866cfb811c8674 |
| mita-cloud-windows-read-r1.yml | 独立实验 | 1 | push | 5cf6ed6fedb54e350438da8a4e866cfb811c8674 |
| mita-cloud-windows-roles-r1.yml | 独立实验 | 1 | push | 5cf6ed6fedb54e350438da8a4e866cfb811c8674 |
| model-first-continuation-handoff-114.yml | 一次性验证 | 1 | push | 7b78ce9841bf5952e92a3c9247943d00b066ca87 |
| model-first-continuation-handoff-116.yml | 一次性验证 | 1 | push | 7882a655cb7e98f85bb83e0a0bcc6479a37b8c94 |
| nonpublishing-kit-pin-regression-115.yml | 产品主线 | 1 | push | 7882a655cb7e98f85bb83e0a0bcc6479a37b8c94 |
| personal-cloud-installable-001.yml | 产品主线 | 1 | push | f63eaccd1d74cffbbd780ef00f337cb0bdb53a84 |
| r32-clean-cloud-proof.yml | 历史兼容 | 1 | push | 0d4e220ed097a9d3d90c83179300767d75725af8 |
| selected-result-keep-preflight-089.yml | 独立实验 | 3 | push | d766993dd9fce4da448ae3c38dedea55e8164811 |
| v1-cloud-integration.yml | 产品主线 | 96 | push | f63eaccd1d74cffbbd780ef00f337cb0bdb53a84 |
| v1-pure-integer-data-042.yml | 独立实验 | 1 | push | f5956ed44c5e0a03d0c86880cee5a3715a136cc2 |
| w06-intent-binding-baseline.yml | 产品主线 | 1 | push | f63eaccd1d74cffbbd780ef00f337cb0bdb53a84 |
| w07-cloud-mainline-final-handoff.yml | 独立实验 | 1 | push | 27e6076410da9767fa9cbf8561bb30c146528a59 |
| w07-cloud-mainline-final-q01.yml | 独立实验 | 1 | push | 27e6076410da9767fa9cbf8561bb30c146528a59 |
| w07-cloud-mainline-final-q03-rt.yml | 独立实验 | 1 | push | 27e6076410da9767fa9cbf8561bb30c146528a59 |
| w07-cloud-mainline-final-q04.yml | 独立实验 | 1 | push | 27e6076410da9767fa9cbf8561bb30c146528a59 |
| w07-cloud-vertical-q03-file.yml | 独立实验 | 1 | push | 592850b564693c875bd77b595009b8b2afd45621 |
| w07-cloud-vertical-q04.yml | 独立实验 | 1 | push | 592850b564693c875bd77b595009b8b2afd45621 |
| w07-cloud-wread-q04.yml | 独立实验 | 3 | push | e292722723481eed87256ed6bf4e2e7c7977c0e9 |
| w07-dual-q01-reconcile-r2.yml | 独立实验 | 1 | push, workflow_dispatch | 4f3b60514305a410cb7611b74fee8e375af6739c |
| w07-dual-q01-windows.yml | 独立实验 | 1 | push, workflow_dispatch | 37759239aa53f779fc59505b3b9e35890ac63e58 |
| w07-dual-q04-role-r2.yml | 独立实验 | 1 | push, workflow_dispatch | 4f3b60514305a410cb7611b74fee8e375af6739c |
| w07-dual-q04-windows.yml | 独立实验 | 1 | push, workflow_dispatch | 37759239aa53f779fc59505b3b9e35890ac63e58 |
| w07-q04-cloud-boundary.yml | 独立实验 | 1 | push | a34433175d88e36a6beffa329786fb4d271d53d7 |
| w07-q04-explicit-carrier.yml | 独立实验 | 1 | push | a34433175d88e36a6beffa329786fb4d271d53d7 |
| w07-q04-k-pr44-adapter.yml | 独立实验 | 1 | push | a34433175d88e36a6beffa329786fb4d271d53d7 |
| w07-q04-k-preclaim.yml | 独立实验 | 1 | push | a34433175d88e36a6beffa329786fb4d271d53d7 |
| w07-q04-native-cancel.yml | 独立实验 | 1 | push | a34433175d88e36a6beffa329786fb4d271d53d7 |
| w07-q04-original-readiness.yml | 独立实验 | 1 | push | a34433175d88e36a6beffa329786fb4d271d53d7 |
| w07-q04-provider-link-boundary.yml | 独立实验 | 1 | push | 15187ee4a8c68ff52b256c92571cdedb5cc4284e |
| w07-q04-w-effect-boundary.yml | 独立实验 | 1 | push | eda58c7040366a3bbb8887db9a3597102526121c |
| w07-r11-native-scm.yml | 独立实验 | 1 | push | 31355f1fc8e06c7f87e26a5ad1a5b9c3a46f9440 |
| w07-r11-rt-retest.yml | 独立实验 | 1 | push | 31355f1fc8e06c7f87e26a5ad1a5b9c3a46f9440 |
| w07-r4-windows-replay.yml | 历史兼容 | 1 | push | 31355f1fc8e06c7f87e26a5ad1a5b9c3a46f9440 |
| w07-r58-native-readonly-cloud.yml | 独立实验 | 1 | push | 19532d568d45b49698baeb894fd3e578568c2f30 |
| w08-ci-protected-consumption-088.yml | 一次性验证 | 1 | push | 803d53d0897cbfa1513cb9d60f8487972327f7e5 |
| w09-host-selection-config-witness-129.yml | 一次性验证 | 1 | push | f63eaccd1d74cffbbd780ef00f337cb0bdb53a84 |
| w09-local-host-isolation-witness-134.yml | 一次性验证 | 1 | push | 2b184d2f07346095675067e74f9dac3612c8bd95 |
| w09-local-host-launch-contract-128.yml | 一次性验证 | 1 | push | f63eaccd1d74cffbbd780ef00f337cb0bdb53a84 |
| w09-local-mcp-preview-witness-126.yml | 一次性验证 | 1 | push | f63eaccd1d74cffbbd780ef00f337cb0bdb53a84 |
| w11-local-first-byte-custody-136.yml | 一次性验证 | 2 | push | f63eaccd1d74cffbbd780ef00f337cb0bdb53a84 |
| w11-local-occurrence-observation-witness-131.yml | 一次性验证 | 1 | push | f63eaccd1d74cffbbd780ef00f337cb0bdb53a84 |
| w11-sealed-third-reader-137.yml | 一次性验证 | 1 | push | f63eaccd1d74cffbbd780ef00f337cb0bdb53a84 |
| w11-streaming-occurrence-capture-witness-133.yml | 一次性验证 | 1 | push | f63eaccd1d74cffbbd780ef00f337cb0bdb53a84 |
| w12-installed-workspace-preview.yml | 产品主线 | 1 | push | f63eaccd1d74cffbbd780ef00f337cb0bdb53a84 |
| w14-132-portable-diagnostic.yml | 一次性验证 | 1 | push | 88df59c0a73c9a572ccf02a4c86225d58026fb26 |
| w14-132-verifier-compat-fix.yml | 一次性验证 | 1 | push | 88df59c0a73c9a572ccf02a4c86225d58026fb26 |
| w14-approved-kit-download-036.yml | 一次性验证 | 1 | push | 64c2c19f18f6a0f5790be88755771ee293f0f3bd |
| w14-approved-kit-transfer-036.yml | 一次性验证 | 1 | push | edbe2bf92c6f83c25b215ce90c199229ff3fda4f |
| w14-fixed-offline-delivery-kit-121.yml | 独立实验 | 1 | push | f63eaccd1d74cffbbd780ef00f337cb0bdb53a84 |
| w14-offline-install-kit.yml | 产品主线 | 5 | push | f63eaccd1d74cffbbd780ef00f337cb0bdb53a84 |
| w14-real-first-check-witness-127.yml | 一次性验证 | 1 | push | 88df59c0a73c9a572ccf02a4c86225d58026fb26 |
| w14-selected-verdict-kit-094.yml | 独立实验 | 1 | push | 3220f098439bec425f4a7b9b022b518bbdb4c960 |
| w48-restricted-recovery-coverage.yml | 历史兼容 | 1 | push | 590355322028d2ee4d399fb8dc9b9d64f16c6378 |
