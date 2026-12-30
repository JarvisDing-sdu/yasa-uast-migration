# 复核分支和数组读写实验

本轮用已有 C/C++ 前端，从值的偏差追到 Analyzer。没有从零接入新语言。实验和复核由同一 Agent 分步执行。实际运行、两种提取方式和无观测器对照是不同检查手段，未做独立人员盲审。

## 直接复算

在集成仓库根目录执行。离线复算只需要 Python 3.14 标准库和仓库内前几轮的脚本、归档。脚本使用断言，不能加 `-O`。

```bash
R=workstreams/uast-adaptation/validation-20261221-branches
(cd "$R" && sha256sum -c SHA256SUMS)
python3 -B "$R/replay/verify.py"
```

可选 `--engine engine` 核对本机 Engine 的 TypeScript 源码、原生提取器和七份测试文件是否与实测完全相同。换机器重建后，即使源码相同，二进制摘要也可能变化。`--write` 从归档重新生成 `summary.json` 和 `readings.csv`，`viewer.py` 重建离线页面。

| 材料 | 可以复核的内容 |
| --- | --- |
| [paired.tar.xz](../evidence/paired.tar.xz) | 七组输入、三种编译设置的执行记录、观测与普通 Worker 的 UAST、调用图、清单、取值日志、两个中间版本的补丁。C 与 C++ 的 `bounds-in` 还留有原生 AST |
| [checks.tar.xz](../evidence/checks.tar.xz) | 九组历史程序的新读数、Recast 源码摘要与编译数据库、两次批量清单、逐文件指纹与调用位置。历史预期来自[上轮归档](../../validation-20261221/evidence/r13/cases.tar.xz)。仅凭项目指纹不能复原完整的项目树 |
| [changes.patch](../evidence/changes.patch) | 相对 Engine `4741f7861e447722b99a188d450dcc8902b0e078` 的最终改动，含 6 项新增单测。两份中间补丁也各自基于该提交 |
| [tests.json](../evidence/tests.json) | 版本摘要、完整测试范围、单测失败及通过日志、中断说明。最终版本 `npm run typecheck` 通过，7 份测试文件共 290 项通过，含表达式测试 33 项 |

首次并行运行触发了临时目录用户配额。随后分组重跑，OpenCV 的大文件改用单任务串行处理。两次中间复测和一次完整单测中途终止，未用不完整结果计分。核对了归档中 476 对观测与普通 Worker 的输出，包含原始输入、补测和用于定位的中间版本。该数不能当作独立样本量。

## 从源码再跑一个案例

实测环境为 Linux、Node.js 22.22.1、Python 3.14.4、Clang 23.1.8、GCC 15.2、GLib 2.88.0。需已安装 Engine 依赖并构建对应的原生提取器。以下命令使用安装好的编译器，生成文件放在新目录中。

```bash
R="$PWD/workstreams/uast-adaptation/validation-20261221-branches"
export PATH="$PWD/runtime/llvm-23.1.8/bin:$PATH"
out=$(mktemp -d)
python3 -B "$R/replay/freeze.py" "$out/cases" --group variation --recast .
python3 -B "$R/replay/run.py" "$out/cases" "$out/measured" --engine engine --only variation-0-c
```

`variation` 不引用外部头文件，`--recast .` 在这组中不会读取任何文件。`freeze.py` 先固定预期、源码和输入，再用 Clang 的 `-O0`、`-O2` 和 GCC 的 `-O2` 运行。`run.py` 在临时副本中记录 `observe_integer` 的参数，并用不加记录器的原版 Worker 跑同一输入。配置中没有设置实际的来源或汇聚口。命令沿用 [measure.py](../../validation-20261220-references/opensubdiv/measure.py) 的 `--language c-cpp --astBackend clang --dumpAllCG`，保留值分析。默认自动提取须实测为 `native`，另用 `--nativeExtractor off` 复核 CLI 提取。

## 样本和局限

1. `conditions.py`、`writes.py`、`guards.py`、`thresholds.py` 合计 72 个不同程序。前两次测 `unrelated-c` 和 `unrelated-cpp` 使用相同源码，原始 2 个输入不足，最终按每个程序 6 个输入计。只观察可执行输入能达到的值。
2. `transfer.py` 直接使用 Opus 的 `celt/arch.h` 和 Imath 3.1.12 的 `ImathFun.h`。用 `--libraries` 指向包含 `opus/`、`imath/` 和 `imath-build/config/` 的目录。第一轮有 10/90 处偏差，促成对嵌套表达式的修复。另两份真实头文件来自 GLib 和 Recast。每个仓库只抽查指定行为。
3. `variation.py` 的种子为 20261221。第二轮有 6/84 处偏差，集中在读回先写入的下标。最终版本固定后，`resample.py` 用种子 20261222 换一组输入。86 个位置均吻合。两组都是对同一类程序的抽样，C 和 C++ 还共用了部分程序结构。
4. `regression.py` 复用[历史实验](../../validation-20261221/README.md)的九组原始输入，对两种提取方式复跑 152 个程序，仅启用读数记录器。`project.py` 用 Recast Navigation 1.6.0 的 Release 构建，关闭 DEMO、EXAMPLES 和 TESTS，比较 30 个单元。重跑时传入空工作目录、`--project`、`--db`、`--base` 和 `--engine`。按原清单核对 156 份输入文件及 30 个主文件。重建编译数据库会有新摘要，应单列为新实验。

比较保留语法结构、值、位置和声明间的一致引用，归一化进程内 ID 及计时。收窄判断限于可确认的内置整数比较和完整的小候选集，最多 16 项。双条件关联限于同一次调用里稳定的按值整数参数。沿未覆盖路径最多额外回看四次写入，达到上限时保留剩余候选。对任意指针、循环和所有路径的精确求值仍未证明。
