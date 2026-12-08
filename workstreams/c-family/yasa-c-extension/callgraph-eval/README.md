# Yasa C 与 CodeGraph：调用图对比评测

对比对象是两个工具输出的**调用图**（哪个函数调用了哪个函数），按准确率和召回率评分；不比较漏洞检测。方法的通俗说明见 [reports/CodeGraph与Yasa对比说明.pdf](reports/CodeGraph与Yasa对比说明.pdf)。

## 当前完整调用图验收

C 和 C++ 统一使用 Engine 的 `--language c-cpp --astBackend clang --callgraphOnly --dumpAllCG`，并提供源码路径、编译数据库和构建目标配置。按项目计时，完整图包含直接调用、函数指针和回调，耗时预算为同一目标 CodeGraph 的 5 倍。直接调用按冻结参考集计分，间接调用按调用点和已核实的候选目标核对。

2026-12-08 复测中，libuv 用时为 CodeGraph 的 20.6 倍，Abseil strings 为 60.8 倍。libuv 线程池两个调用点的十个已核实回调目标全部找回。[PR #11 提交报告](reports/full-callgraph-20261208/PR-11.md) · [完整调用图复测与逐项数据](reports/full-callgraph-20261208/结果.md) · [PR #12～#14 回调补全、跨平台兼容与原生 Clang 前端提速报告](reports/full-callgraph-20261208/PR-12-to-14.md) · [前端提速通俗说明（PDF）](reports/full-callgraph-20261208/YASA-C++前端提速说明报告.pdf) · [下一步提升工作指南](reports/full-callgraph-20261208/下一步提升工作指南-20261208.md)

## 引擎 PR 上的 C 前端单 worker 复测

使用 [引擎 PR #15](https://github.com/JarvisDing-sdu/yasa-engine/pull/15) 的干净提交 `57f4f0a` 重新构建 CLI、原生 Clang 插件和驱动。在同一台 Mac 上，三个项目分别交替运行四次，每个前端各两次。下表给出端到端耗时中位数。[原始参数、产物指纹和逐轮评分](results/mac-c-frontend-engine-pr-2026-12-08.json)

| 项目 | 编译单元 | Tree-sitter | Clang | 直接调用位置及目标（Tree-sitter / Clang / 参考） |
| --- | ---: | ---: | ---: | ---: |
| Kilo | 1 | 1.332 s | 1.332 s | 80 / 80 / 80 |
| Jansson 2.14 | 12 | 2.454 s | 2.326 s | 661 / 662 / 662 |
| zlib 1.4 | 15 | 6.248 s | 5.141 s | 324 / 324 / 324 |

在这三个项目上，两种前端都找到了独立参考中的全部函数定义和直接调用函数对。每个前端在同一项目的两张图都逐字节相同。

## 开发工作树的配对记录（2026-12-08）

在 Apple M4 上，使用同一份源码、Node 24.16.0 和正式入口 `dist/main.js --language c --checkerIds callgraph --dumpAllCG --workerCount 1`。两种前端交替运行，每次启动新进程并使用新的报告目录。表中为从启动 CLI 到调用图写出并退出的耗时中位数。操作系统文件缓存在各轮间保留。此组数据来自迁移开发工作树，JSON 记录了实测产物的指纹。上方的 `--language c-cpp` 有单独的验收记录。

| 项目与逐轮结果 | 编译单元 | 每个前端的次数 | Tree-sitter | Clang | 直接调用位置及目标（Tree-sitter / Clang / 参考） |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Kilo](results/mac-kilo-clang-tree-sitter-paired-2026-12-08.json) | 1 | 2 | 1.83 s | 1.40 s | 80 / 80 / 80 |
| [Jansson 2.14](results/mac-jansson-clang-tree-sitter-paired-2026-12-08.json) | 12 | 2 | 2.59 s | 2.54 s | 661 / 662 / 662 |
| [zlib 1.4](results/mac-zlib-clang-tree-sitter-paired-2026-12-08.json) | 15 | 2 | 6.07 s | 5.91 s | 324 / 324 / 324 |
| [libcurl](results/mac-libcurl-clang-tree-sitter-paired-2026-12-08.json) | 190 | 3 | 36.59 s | 34.81 s | 7,482 / 7,479 / 7,510 |

zlib 使用 ARM64 目标宏 `__ARM_FEATURE_CRC32=1`。历史 Tree-sitter 配置遗漏这个宏，跳过了 `crc32_z` 的 5 处调用。加入该宏后，两个前端都匹配全部 324 处。Jansson 的一处差异来自 `dump.c` 中同一个调用的行号。Clang 与参考均为 238 行，Tree-sitter 为 239 行。libcurl 的 25 个精选间接调用位置及目标在两种前端上均全部匹配。

## 报告

| 文件 | 内容 |
| --- | --- |
| [PR-12-to-14.md](reports/full-callgraph-20261208/PR-12-to-14.md) | Engine PR #12～#14：普通变量跨文件回调、macOS 兼容、纯 TS 前端提速与独立 C++ LibTooling 原生提取器验收 |
| [YASA-C++前端提速说明报告.pdf](reports/full-callgraph-20261208/YASA-C++前端提速说明报告.pdf) | 图文通俗版说明：为什么之前慢、三步如何入手改造、提速 2.37× 与零漂移实测结果及后续规划 |
| [下一步提升工作指南-20261208.md](reports/full-callgraph-20261208/下一步提升工作指南-20261208.md) | 面向 Linux 实测、后端引擎建图减负与 C++ 多态/STL 能力补全的下一阶段行动指南 |
| [01-small-projects-comparison.md](reports/01-small-projects-comparison.md) | 首轮对比：kilo、linenoise 两个小项目和一组 C 语义样本 |
| [01-small-projects-reproduce.md](reports/01-small-projects-reproduce.md) | 首轮对比的复现步骤 |
| [02-curl-comparison.md](reports/02-curl-comparison.md) | curl（libcurl 静态库完整配置）大项目对比，含 parser 条件编译边界修复前后 |
| [02-curl-protocol.md](reports/02-curl-protocol.md) | curl 对比的评分口径 |
| [03-curl-callback-fix-retest.md](reports/03-curl-callback-fix-retest.md) | 回调解析修复后在 curl 上的复测 |
| [04-callback-edge-audit.md](reports/04-callback-edge-audit.md) | 回调修复新增调用边的精确率审计（clang 类型核对 + 人工抽样） |
| [05-c-family-route-b-batch-20261206.md](reports/05-c-family-route-b-batch-20261206.md) | 20 个 C/C++ 项目的 Clang 路线 B、UAST 转换和 CodeGraph 批量评测 |

报告中“未提交的修复候选”等描述是撰写时的状态。对应的代码已随本次更新提交：

- parser 条件编译边界修复：JarvisDing-sdu/yasa-uast，分支 `fix/c-preprocessor-conditional-boundary`
- 回调解析修复：JarvisDing-sdu/yasa-engine，分支 `fix/c-callback-resolution`

## 结果数据

- `results/small-projects-results.json`：首轮对比的计数与明细。
- `results/curl/`：curl 对比的分数（`results.json`）、错配明细（`mismatches.json`）、Yasa 运行配置，回调修复版的分数和明细（`yasa-callback-*.json`），以及冻结的回调样本（`indirect-gold.json`，11 个调用点 / 25 条目标边）及其说明。
- `results/curl-callback-audit/`：新增回调边的审计数据：clang 独立提取的字段存储（`curl-field-stores.json`）、逐条类型核对（`type-level-check.json`）、固定种子抽样与逐条人工判定（`level2-*.json`）。

## 脚本

`scripts/` 是评测时实际使用的脚本，路径仍按原评测工作区的目录结构编写（例如 `curl-large/`、`callback-fix/`），需要放回对应结构或按需修改路径后运行。

## 与原件的差异

为避免公开本机目录，本目录中文本文件里的本机工作区路径已替换为 `<workspace>`，并对一处措辞做了中性化修改。因此 `results/curl/indirect-gold.json` 与评测时冻结的原件不是逐字节相同：

- 原件 SHA256：`64d8f77f8e0599683012cbf19fa01be3c4aa12b176e2f024373de49e9dcf41e1`（见 `indirect-gold.original.sha256`，分数文件中的 `curated_gold_sha256` 也指原件）
- 本目录副本 SHA256：`ff8f0d14d119fabeb0a1739f383475007c46a968bf31094fb24c1b069eeaa7ca`

逐字节一致的原件、完整的 clang 标准答案（约 28 MB）、CodeGraph 数据库、各工具原始输出和日志在下面的证据包中。证据包内的路径未做替换。

## 证据包（GitHub Release `c-callgraph-eval-2026-11`）

| 文件 | 大小 | SHA256 |
| --- | ---: | --- |
| `Curl-C-callgraph-evidence.zip` | 13.5 MB | `177e9662cab8f178978b69c7c345f7d67fdf8a28a2da2de406ca36e9594b829d` |
| `C-callgraph-reproduction.zip` | 2.1 MB | `47eafe487ed51bf3138bb360392bde769574c5efb4da10d53ed593debbff9e8e` |
| `C-parser-boundary-repro.zip` | 0.8 MB | `eda02f5998b0a41b8151ab7ea8bbacc949cea771ac700ebd831432dcc5111738` |
| `Curl-C-callback-fix-evidence.zip` | 1.6 MB | `d741fc59b5c70efa8af3bda5d4f315c9d9a089b19078b5b100933720b47fd8bd` |
