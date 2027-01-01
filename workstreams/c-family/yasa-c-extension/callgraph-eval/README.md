# Yasa C 与 CodeGraph：调用图对比评测

对比对象是两个工具输出的**调用图**（哪个函数调用了哪个函数），按准确率和召回率评分；不比较漏洞检测。方法的通俗说明见 [reports/CodeGraph与Yasa对比说明.pdf](reports/CodeGraph与Yasa对比说明.pdf)。

## 当前完整调用图验收

C 和 C++ 统一使用 Engine 的 `--language c-cpp --astBackend clang --callgraphOnly --dumpAllCG`，并提供源码路径、编译数据库和构建目标配置。按项目计时，完整图包含直接调用、函数指针和回调，耗时预算为同一目标 CodeGraph 的 5 倍。直接调用按冻结参考集计分，间接调用按调用点和已核实的候选目标核对。

2026-12-08 复测中，libuv 用时为 CodeGraph 的 20.6 倍，Abseil strings 为 60.8 倍。libuv 线程池两个调用点的十个已核实回调目标全部找回。[PR #11 提交报告](reports/full-callgraph-20261208/PR-11.md) · [完整调用图复测与逐项数据](reports/full-callgraph-20261208/结果.md) · [PR #12～#14 回调补全、跨平台兼容与原生 Clang 前端提速报告](reports/full-callgraph-20261208/PR-12-to-14.md) · [前端提速通俗说明（PDF）](reports/full-callgraph-20261208/YASA-C++前端提速说明报告.pdf) · [下一步提升工作指南](reports/full-callgraph-20261208/下一步提升工作指南-20261208.md)

## 历史基线与 Engine `b29dc6f` 的调用图评测

复现使用普通分析器的历史报告时，按各报告指定的 Engine 版本和配置运行：C 用 `CAnalyzer`，C++ 用 `CppAnalyzer`。下面的命令在 [Engine 6f45fb7](https://github.com/JarvisDing-sdu/yasa-engine/tree/6f45fb7e0aafc786ff92760dca0eae64695214d8) 源码根目录运行，嵌套回调样例应导出 10 个节点、16 条边。

```bash
node --import tsx src/main.ts --sourcePath test/c/callgraph-cases/I_nested_local_callback \
  --language c --analyzer CAnalyzer --checkerIds callgraph --dumpAllCG --workerCount 1 \
  --ruleConfigFile resource/example-rule-config/rule_config_c.json --report ./report-c-baseline
```

Engine `b29dc6f` 统一了 C/C++ 项目调用图入口，无需先跑普通分析器。按[编译数据库和构建配置说明](https://github.com/JarvisDing-sdu/yasa-engine/blob/b29dc6f97368076c1b846d3986821f96522b8694/docs/c-family.md) 运行 `--language c-cpp --callgraphOnly --dumpAllCG`。同一示例在此版本中的路径为 `test/c-family/fixtures/callgraph/I_nested_local_callback/dispatch.c`。在这条路径上，`--checkerIds callgraph` 与 `--callgraphOnly` 调用同一检查器，不能算两条独立基线。

记录版本、实际分析器和前端、命令、构建目标、资源限制及退出状态。保留失败和超时记录，单列其他路线的结果。比较前先对齐源码、分析范围和评分口径，分开统计直接调用和回调。前端或输入不同，耗时、准确率和召回率的差异只能归于整条路线。

## 报告

| 文件 | 内容 |
| --- | --- |
| [C++ 语义评测](../../yasa-cpp-extension/results/cpp-oop-20270101/README.md) | 2027-01-01　Engine `eceaf8f` 的 196 条指定调用边，独立建图与联合分析对照，含 JsonCpp 和 Juliet 81–84。 |
| [cpp-ab-20270101/README.md](reports/cpp-ab-20270101/README.md) | 2027-01-01 C++ A/B 对照：Engine `b29dc6f` vs `eceaf8f` 在 Abseil strings 与 JsonCpp 上的耗时、峰值 RSS、全图/UAST 一致性与 208 项回归核验（[复现与数据说明](reports/cpp-ab-20270101/REPRODUCE.md)） |
| [PR-17.md](reports/full-callgraph-20261208/PR-17.md) | Engine PR #17：C++ 标准库污点摘要架构（`cpp-builtins.ts`）、`std::basic_string` 建模与原生提取器 C++17 一致性 |
| [PR-16.md](reports/full-callgraph-20261208/PR-16.md) | Engine PR #16：后端 CPU 剖析、未绑定 UAST 有界内存交接提速（5/5 全胜零漂移）及被拒候选实测记录 |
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
