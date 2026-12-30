# 如何复核这一轮实验

[结论和例子](../README.md) · [源码与读数](../readings.html) · [版本摘要](../summary.json) · [文件校验表](../SHA256SUMS)

## 先从归档重算

在集成仓库根目录运行。使用 Python 3.14 标准库，保留同级历史实验目录，启用断言。第一条指令不需要安装编译器、下载项目或执行归档里的程序。第二条还需要包含基线提交的 Engine 仓库、R13 源码和测试，以及同一份原生提取器。

```bash
P=workstreams/uast-adaptation/validation-20261221
python3 -B "$P/replay/verify.py"
python3 -B "$P/replay/verify.py" --engine engine --patches
```

只想看示例时，单独打开 [readings.html](../readings.html) 即可。要把复核材料交给同学，可复制 `validation-20261221/`，再按 `summary.json` 的 `previous_inputs` 清单保留 76 份历史文件的相对路径。本轮将这组材料移到临时目录，清空继承的环境变量后只设置 `HOME`、`PATH` 和 `LC_ALL`。没有复制 Engine 工作区，第一条指令仍能重算出相同的表格和页面。

[verify.py](verify.py) 先核对文件摘要与归档内部索引，再从原始记录重算并逐字节比较 `summary.json`、`units.csv`、`readings.csv` 和 `readings.html`。`--write` 仅用于生成这些派生文件及校验表。它不会运行 Engine，也不会修改归档。

- `readings.csv` 的一行由程序名和原始行号确定。`initial` 为初值，`expected` 为三次原生执行都证实的值。空白表示该版本未测，`unknown` 表示确实测过而未能确定。`rN_diagnostics` 记录整个程序的转换诊断条数，切勿按六行相加。
- `units.csv` 的一行是一个编译条目。`conversions` 是该条目 15 类转换诊断的总和。`frontend` 记录实际提取器。列出的是选定构建目标，源文件数和编译单元数可能不同。
- `summary.json` 中 `measurements.final152` 记录 R12 和 R13 在同一组 152 个程序上的对照。`coverage_by_revision` 只列各版实测覆盖面，早期版本分母不同。`rounds` 记录每版的回归、真实项目和导出核对结果。`previous_inputs` 列出复用的历史文件。

## 版本及分工

集成仓库基线 `9c8d2f76c10072c70fa8cf28c09727a354eabdb3`，Engine 基线 `906c7a83d9d86c63c96412b69767f89b6cb47a0d`，UAST 基线 `6f10528fa45e98312279163ffefbcd25cb128758`。R9 到 R13 是本地实验快照，编号不代表 Git 提交。每份 `changes.patch` 都以同一 Engine 基线为起点，并包含当时新增的 TypeScript 文件和两份修改过的测试。一次只应用一份。

实验结束后，R13 的 14 个文件已提交到 [Engine `4741f7861e447722b99a188d450dcc8902b0e078`](https://github.com/JarvisDing-sdu/yasa-engine/commit/4741f7861e447722b99a188d450dcc8902b0e078)。新克隆本次集成版本后，运行 `git submodule update --init engine` 即可取到该源码，无需再应用补丁。可用 `git ls-tree HEAD engine` 查看集成仓库记录的提交号，用 `git -C engine rev-parse HEAD` 核对本地版本。

| 快照 | 代码及证据 | 本次对照使用的范围 |
| --- | --- | --- |
| R9 | [上轮补丁](../../validation-20261220-references/opensubdiv/evidence/changes.patch) | 36 个程序的旧版结果存入 R10 的 `cases.tar.xz` |
| R10 | [补丁](../evidence/r10/changes.patch) · [记录](../evidence/r10/) | 引用返回、字节偏移、目标平台布局和调用位置 |
| R11 | [补丁](../evidence/r11/changes.patch) · [记录](../evidence/r11/) | 图像行跨度、字段、求值顺序、整数转换与大表体积 |
| R12 | [补丁](../evidence/r12/changes.patch) · [记录](../evidence/r12/) | Clang 整数别名和下标求值。九项目最后一次正式导出 |
| R13 | [补丁](../evidence/r13/changes.patch) · [记录](../evidence/r13/) | 仅 `c-analyzer.ts` 的生产代码变化以及对应测试。另对 32 个新增程序逐个核对两种导出 |

[snapshots.py](snapshots.py) 将每份补丁分别放入临时目录中的同一基线源码，逐项核验 `src` 下的 TypeScript 文件和原生提取器指纹。最终还核对工作区的两个测试文件。代码指纹不包含操作系统和全部依赖，不能替代完整环境镜像。

本轮由主智能体执行，沿用已有 Clang 前端与历史项目集合，没有重新选型或从零实现新语言。工作顺序为原生执行确认期望、受控观测、定位最早偏差、最小用例修复、旧输入复跑、用新增写法检查适用范围。本轮没有另行分派子智能体。历史协作与本次实测分别记录。

## 如何判定一个值正确

1. [readback.py](readback.py) 先写出源程序、辅助函数、原始行号、期望值、头文件指纹和构建参数。用 Clang `-O0`、Clang `-O2` 和 GCC `-O2` 编译执行。C++ 分别使用 `clang++` 与 `g++`。输出必须逐行等于预先写下的结果。152 个程序共有 456 次参考执行，在各快照之间复用。
2. 使用 `--language c-cpp --astBackend clang`。在 `--nativeExtractor auto` 和 `off` 下分别核对实际为 `native` 和 `cli`。两种模式都要正确。它们使用同一语言入口。
3. 通过 `--dumpAllCG` 的实际 Worker 执行路径，在临时 Engine 副本中用[观察器](../../validation-20261220-behavior/replay/observe.cjs)记录 `observe_integer(value, __LINE__)` 收到的两个值。`taint_flow_c_cpp_input` 的 `sources` 和 `sinks` 均为空。每次同时运行未加观察器的版本。核对输入摘要、编译单元、状态、规范化的树、调用图与 SARIF，避免观察器改动结果。
4. [receipts.py](receipts.py) 验证每次观察的文件、行号、数量、顺序和值类型。未确定按错误计。每个程序六个位置全部命中才计为整例正确。[measurements.py](measurements.py) 按同一程序同一行连接各轮数据，同时核对初值和期望。不同模式、重复回放和原生执行均不会扩大样本量。
5. [qualify.py](qualify.py) 在 R12 与 R13 之间逐项核对 304 组规范化 UAST、调用图和 SARIF。跨轮不要求包含编译上下文的 manifest 产物摘要相同。模式内的观察版与对照版仍须通过完整检查。地址标识按首次出现顺序重命名，保留复用关系。
6. [sensitivity.py](sensitivity.py) 在内存中改变 57 份记录，验证计分器能识别丢失、重复、错序、错值、错误前端、损坏根节点、错误类型和错误平台布局等情形。先校验原件，再验证修改副本会被拒绝。另有历史面板的 30 项自检，两者均不计入程序数量。

## 样例和证据在哪里

| 生成器 | 程序数 | 核对内容 |
| --- | ---: | --- |
| [planes.py](planes.py) 与 [crossings.py](crossings.py) | 22 + 14 | 引用返回、字节寻址、边界与 6 个 OpenEXR 头文件样例 |
| [vision.py](vision.py) | 14 | OpenCV 4.10.0 `types_c.h` 中的图像访问宏，C++ 编译，`-DNDEBUG`，没有链接整库 |
| [fields.py](fields.py) 与 [boundaries.py](boundaries.py) | 20 + 14 | 字段别名、读写顺序和窄化 |
| [glib_cases.py](glib_cases.py) 与 [aliases12.py](aliases12.py) | 20 + 16 | GLib 2.88.0 `garray.h` 第 69 行和不依赖 GLib 的整数别名 |
| [raster.py](raster.py) 与 [qualifiers.py](qualifiers.py) | 16 + 16 | Leptonica 1.85.0 `arrayaccess.h` 和独立的指针限定样例 |

GLib 在 R11 固定后首次用于这项行为测量，结果放在 `r11/transfer.tar.xz`。Leptonica 是九项目之一，四字节宏行为样例在 R12 固定后加入，旧结果留在 `r12/raster.tar.xz`。两组结果都参与了后续定位，修复后的重测只算回归。`qualifiers.py` 的 16 个程序在 R13 固定后编写，用于检验新的写法。它们与修复针对同一语义，未作独立随机抽样。

每版 `cases.tar.xz` 保存输入、原生输出和观察版与对照版的报告。`r12/cases.tar.xz` 中的 `type-proof.json` 保存 `a.len - 1` 的八组节点摘录。节点 ID 仅在同一次调用的同一编译单元内连接 Clang 和 UAST。[current.py](current.py) 核对声明类型 `guint` 与底层类型 `unsigned int`。未保存全部 Clang 大树。

OpenCV 这 14 个程序都有 29 条外部初始化提示，Worker 状态为 `partial`。这类提示与 UAST 转换诊断分栏。对 `mat-element` 按生成位置逐项追溯至 `/usr/include/c++/15/functional` 第 303–331 行的标准库占位对象。没有把一个程序的定位外推为全部程序的逐条归因。

## 导出、规模和历史回归

- [trees.py](trees.py) 与 [check_values.py](check_values.py) 对照 `--dumpAST` 与 `--dumpAllAST`，再对照行为运行中的位置和类型标记。R10、R11、R12 分别核对 36、84、120 个程序。GLib 和 Leptonica 首测另有独立归档。R13 对 32 个新增程序复核这两条指令。目标布局覆盖 C 与 C++，每种语言五组配置，涵盖 i386 Linux、x86-64 Linux、x86-64 Windows 和两种普通 `char` 符号配置。只做跨目标导出，不执行跨平台二进制。
- [九项目固定输入和导出命令](../../validation-20261220/replay/README.md#重新导出真实项目)及 [project_check.py](project_check.py) 约束相同构建目标。`r12/projects.tar.xz` 保存编译条目、输出指纹、见证位置和两张大树的查表记录。15 个单文件与批量结果最初存在差异，归一化 `typeAliasDeclId` 的 83 次引用并保留相同 ID 的对应关系后通过。两份 OpenEXR 大树采用流式核验。离线复核检查存档凭据，不重新生成约 3.69 GB 的树。
- [type_impact.py](type_impact.py) 对比 R11 和 R12 的完整项目输出。允许进程内 ID 重命名和提取耗时变化，并逐一识别新增的 `_meta.clang.integerType`。472 个单元中有 435 个新增标记，共 312,593 处。去掉这类已核对的新增标记后，其余规范化内容一致。标记数不代表修复数。
- [history.py](history.py) 验证 303 个历史程序的两个模式、137 个单文件与跨文件程序的 742 个位置，以及另外 10 个 OpenSubdiv 驱动的 100 个位置。OpenSubdiv 的 `scheme.h` 第 289 行由两个待处理位置表达式恢复为文件名和行号，其余每个驱动仍有 125 条转换诊断。这些集合的得分不与新 152 个程序相加。

## 怎样重新跑一个例子

本机为 Linux x86-64，Python 3.14.4、Clang 23.1.8、GCC 15.2.0、Node 22.22.1。需要准备对应版本的 Engine 依赖与 Clang 原生提取器。以下命令在新目录中重新生成普通只读指针样例，不依赖第三方项目源码。

```bash
P=workstreams/uast-adaptation/validation-20261221
A=$(mktemp -d)
python3 -B "$P/replay/readback.py" "$A/qualifiers" --cases qualifiers --freeze "$A" --jobs 2
python3 -B "$P/replay/readback.py" "$A/qualifiers" --engine engine --out "$A/qualifiers13" --minimal --jobs 2
```

先检查 `auto.json`、`off.json` 中的 `wrong`、`ordered` 和 `unresolved`。新路径会产生新的编译条目标识和计划摘要，不能用新路径的文件覆盖旧证据。用 [header_check.py](header_check.py) 回放 OpenSubdiv 时，输入目录来自[上一轮复现步骤](../../validation-20261220-references/opensubdiv/README.md)。

## 中断和重跑

保留失败日志。R10 曾遇到磁盘配额限制，第一次 OpenEXR 批量只完成 24 个单元。重跑完成批量后，单文件大树核对仍在第 18 个条目中断，因此 R10 独立核实的单文件结果仅为其他八个项目的 337 个单元。R11 减小输出后两种导出均通过。

R12 首轮 OpenEXR 批量在 69 个单元后中断。Leptonica 有一个单文件导出失败，保留了单独复验和整组重跑记录。OpenCV 的中间产物清理与压缩核验曾有冲突，后续调整为同一任务完成核验后再释放文件。另一次命令行导出遇到写入配额限制，相关的 14 个程序全部重新导出。首次平台断言尚未包含新整数标记，依据目标平台的 Clang 宏补齐预期后重跑。

R13 首轮解析器测试缺少可选插件路径，且沙箱内有报错并出现等待输入的 Clang 进程。该轮终止，日志留存。配齐插件并在沙箱外重跑，全部 23 份解析器测试文件通过。旧回归完成 240 个程序后进程也曾中断。复跑时逐批核对版本、工具、观察器和样例顺序，重跑未完成的批次。所有正式统计仅采用完整的批次。
