# YASA C 语言扩展工作流

**[C 靶场说明](benchmark/README.md)给出 230 道语义题和 20 道 API 题的分类、配对和评分方式。[统一测试目录](../../../engine/test/c-family/README.md)另有 48 道 C++ 语义题。** 下文保留早期 C 扩展的实现和验收记录。

目标：让 YASA 支持 C 语言的污点分析，并按 Python 迁移的验收方式（单测、靶场语义流通、大项目解析、真实靶场命中率）评估质量。

```text
C 源码 → uast/parser-C（tree-sitter-c + visitor + 宏展开）→ UAST
       → engine CAnalyzer → taint_flow_c_input → SARIF
```

本实现以之前的 C 原型（`sijie52/parser-c`，只有 parser，Engine 部分未入库）为起点：parser 在原型上修复和扩展，Engine 部分重新实现。

## 目录

- `docs/C扩展-设计与实现.md`：架构、相对原型修复的缺陷、Engine 语义、规则与已知局限；
- `docs/C扩展-四项验收报告.md`：四项验收的数据、命令、固定版本与误报漏报分析；
- `docs/C扩展-语义修复报告.md`：独立测试复核后的语义修复（struct 按值复制、多级指针、预处理、控制流、链接、libc 模型）：根因、修改、修复前后结果与剩余局限；§6 为 2026-10-29 的嵌套条件与 GNU 变参宏补充修复；
- [benchmark/sast-c/](benchmark/sast-c/case) 保存 C 污点靶场样例。[value-flow](benchmark/value-flow/README.md) 单独评测 C11 返回值依赖。
- `results/`：最终一次验收运行的结果摘要（sast-c、Juliet、CASTLE、大项目解析）；
- `callgraph-eval/`：与 CodeGraph 的调用图对比评测（小项目、curl、回调解析修复复测与审计）：报告、结果数据、脚本，证据包在 GitHub Release `c-callgraph-eval-2026-11`；
- `patches/`：两个组件仓库的提交补丁及应用方法（本会话无组件仓库推送权限）；
- `scripts/`：
  - `score_c_benchmark.py` 仅供历史整库报告复现。当前成绩由 [score.ts](../../../engine/test/c-family/benchmarks/score.ts) 计算。
  - `juliet_c.py`：在 NIST Juliet C 用例上分批运行并按 bad/good 函数打分；
  - `castle_c.py`：在 CASTLE 上逐文件运行并打分；
  - `c_corpus_parse.ts`：大项目解析覆盖率统计与 UAST dump；
  - `c_semantics_oracle.py`：用 clang 编译运行原始 `c_semantics` 子集。当前两种语言的配对题由 [verify_labels.py](../../../engine/test/c-family/benchmarks/verify_labels.py) 复核。

核心代码在子模块中：

- `uast/parser-C/`：C parser（含按编译配置的预处理 `src/macros.ts`）及单测（69 个）；
- `engine/src/engine/parser/c/`、`engine/src/engine/analyzer/c-family/c/`、`engine/src/checker/taint/c-family/c/`：Engine 接入、分析器与 checker；
- `engine/resource/example-rule-config/rule_config_c.json`：默认 source/sink；
- [Engine 回归](../../../engine/test/c-family/README.md)中的语义回归和调用图样例分别在 `fixtures/semantics/` 和 `fixtures/callgraph/`。

## 历史验收结果

| 验收项 | 结果 |
| --- | --- |
| 1. 功能单测 | parser-C 69/69；Engine `test-c` 111/111 |
| 2. 靶场语义流通（自建 sast-c） | 原 82 个：65/65 检出，17/17 反例无误报；语义回归 82 个：45/45 检出，37/37 无误报 |
| 独立测试复核 | 52 个语义边界用例 52/52（修复前 31/52）；8 个真实 API 用例（默认规则）8/8（修复前 0/8） |
| 3. 大项目解析 | Redis、curl、SQLite 共 2,279 个文件、119 万行：0 崩溃；按 Linux 目标预处理后，配置排除的代码（`#if 0`、Windows/Apple 分支等）不进入 UAST，tree-sitter 识别的函数中 Redis 99.7%、curl 99.8%、SQLite 98.6% 保留在 UAST 中，差额均为被排除的代码；curl 命令行工具完整扫描 2 分 42 秒（语义修复前的数据，本轮未重跑） |
| 4. 真实靶场命中率 | Juliet CWE-78、CWE-134（char + wchar_t，共 6,080 个测试用例）：TPR 100%，FPR 0%；CASTLE 污点类 CWE：TPR 100%，安全样本 FPR 62.5%（带输入校验的写法，见报告） |

详细数据和局限见 [四项验收报告](docs/C扩展-四项验收报告.md)。

## 当前靶场入口

在父仓库根目录运行 `npm --prefix engine run test-c-cpp`。编译配置和评分说明见[靶场说明](benchmark/README.md#运行与评分)。
