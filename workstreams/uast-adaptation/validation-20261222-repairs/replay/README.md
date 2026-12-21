# 如何核对这次修复

[结果与限制](../README.md)　·　[逐单元数据](../units.csv)　·　[调用前后读数](../values.csv)　·　[全部摘要](../summary.json)

## 先复核已经测完的结果

从迁移仓库根目录运行。需要包含 `compression.zstd` 的 Python 3.14，保留 Python 断言。复用相邻目录的原有采集、评分和历史对照代码，保留 `workstreams/uast-adaptation` 的相对目录结构。

```bash
set -euo pipefail
N="$PWD/workstreams/uast-adaptation/validation-20261222-repairs"
R="$N/replay"
(cd "$N" && sha256sum --quiet -c SHA256SUMS)
python3 -B "$R/test_audit.py"
python3 -B "$R/report.py"
python3 -B "$R/readings.py"
```

- [report.py](report.py) 从证据包重新算出结果，逐字节比较 JSON 和四张 CSV。`--quick` 跳过重新解压、归一化每个小程序的两份分析产物。仅在写入新实验目录时才用 `--write`。
- [reconstruct.py](reconstruct.py) 在临时目录展开 Engine 的 `4741f786`，依次应用[上轮工作区补丁](../../validation-20261221-semantics/evidence/changes.patch)与[本轮增量](../evidence/engine.patch)，核对两版 367 份 TypeScript 文件和变更的测试文件。默认使用记录中的原生提取器摘要。下面第二条命令还会读取当前 Engine，实际校验提取器和本轮测试输入。工作区继续开发以后，这项检查可能按预期失败。
- [test_audit.py](test_audit.py) 验证同一行不同名、重载与去重、节点身份差异、读数不确定和缺少旧版读数时的计分。测试本身不计入 Engine 的通过数。

```bash
python3 -B "$R/reconstruct.py"
python3 -B "$R/report.py" --engine engine --quick
```

## 这几组数据分别证明什么

| 检查 | 输入与做法 | 可复核的文件 |
| --- | --- | --- |
| 构建、导出与树根 | 对每个 CMake 目标保留完整参数和所选源文件。用 `--dumpAllAST` 批量跑，`--dumpAST` 逐个复核 | [benchmark.py](benchmark.py)、[trees.tar.xz](../evidence/trees.tar.xz) |
| 结构 | 用同一编译数据库独立运行 Clang。主文件按文件、行、种类与操作符或名字匹配。头文件按路径、函数体起始行和名字匹配，再按行归并 | [structural_checks.py](structural_checks.py)、[主文件参考提取器](../../validation-20261221-new-projects/replay/clang_sites.cpp)、[头文件参考提取器](../../validation-20261221-new-projects/replay/header_bodies.cpp) |
| 两个命令是否一致 | 去掉计时字段，按首次出现顺序规范化 Clang 地址并保留引用关系。若仍不同，另查表达式身份、符号及顺序、主文件操作、头文件与诊断。额外检查不改变严格比较的结论 | [compare_exports.py](compare_exports.py)、[units.csv](../units.csv) |
| 预编译头差异 | 固定 `--dumpAllAST` 和一个 Worker，单独处理、与另一个单元一起处理、再次单独处理。保留四棵完整树，检查 `expandedPchUnits` 和类型别名位置 | [cache_pair.py](cache_pair.py)、[cache-check.tar.xz](../evidence/cache-check.tar.xz) |
| 受控读数 | 调用真实函数，分别使用目标参数和末尾追加 `-O0` 编译执行。独立小程序用 `-O0` 和 `-O2`。同一处两次运行都要相符。另为 14 个程序补测调用前的值 | [上轮选例](../../validation-20261221-new-projects/replay/samples.py)、[新增样例](repair_cases.py)、[readouts.py](readouts.py)、[behavior_checks.py](behavior_checks.py) |
| 历史回归 | 重编译前轮 12 组样例，逐个核对输入和运行值，再检查两种提取方式的候选值集合 | [regression_sets.py](regression_sets.py)、[regression.tar.xz](../evidence/regression.tar.xz) |

**如何读出静态值**　执行 `--language c-cpp --astBackend clang --dumpAllCG`，使用空来源和空汇聚配置。观测组只在临时 Worker 副本的 `buildCallArgs` 中读取已经求出的 `observe_integer` 实参，不再次执行表达式。对照组使用未插桩的 Worker。两者归一化后的清单、UAST、图与 SARIF 必须一致。原生提取和 `--nativeExtractor off` 各跑一对。分析命令报告 `partial` 时退出码为 2，保留该状态，不能把它计作无诊断完成。

**修复前后**　[版本清单](../evidence/versions.json)绑定了旧版、新版、上轮证据和增量补丁。旧版读数放在 [before.tar.xz](../evidence/before.tar.xz)。本轮分为 [项目 C](../evidence/project-c.tar.xz)、[项目 C++](../evidence/project-cpp.tar.xz)、[独立对照](../evidence/control.tar.xz)。真实库程序按调用方语言分组，整库导出按各单元实际语言分组。Jolt 旧版的隔离实验只提供结构参考，没有纳入旧版成绩。中间版本和失败测试另放在 [iterations.tar.xz](../evidence/iterations.tar.xz)。

**可复核的边界**　树证据包保留每个单元的命令、原树摘要、检查结果和提取出的结构位置，不分发整个第三方库或几千份完整大树。要独立重新抽取节点，需按下面的步骤重跑。主文件结构不覆盖宏位置和间接调用。一个命中的头文件行可能有多个模板实例。读数只覆盖指定输入，不衡量整库行为准确率。

## 重新采集

使用 Linux、Clang 23.1.8、CMake 4.2.3、Ninja 1.13.2、Node 22.22.1、Python 3.14.4。Engine 依赖、UAST `6f10528f`、原生提取器及测试插件应与记录一致。`YASA_TEST_CLANG_PLUGIN` 指向测试用 `yasa-project-ast.so`，同目录放 `yasa-clang-driver`。插件只供前端测试使用。另需 GCC、GLib 开发包以及指向 [Recast Navigation 1.6.0 源码目录](../../validation-20261221-semantics/replay/README.md)的 `RECAST`。在剩余空间充足的临时磁盘上运行，期间保留编译产物供配置核对。

```bash
set -euo pipefail
N="$PWD/workstreams/uast-adaptation/validation-20261222-repairs"
R="$N/replay"
P="$N/../validation-20261221-new-projects/replay"
export PATH="$PWD/runtime/llvm-23.1.8/bin:$PATH"
export CC="$(command -v clang)" CXX="$(command -v clang++)"
W="$(mktemp -d /tmp/yasa-check-XXXXXXXX)"
export W TMPDIR="$W" PYTHONDONTWRITEBYTECODE=1
all="libxmp sndfile hdf5 openal assimp jolt"
python3 - "$P/projects.json" "$W" <<'PY'
from pathlib import Path
import json, subprocess, sys
for n, recipe in json.loads(Path(sys.argv[1]).read_bytes()).items():
    dest = Path(sys.argv[2]) / (n+'.tar.gz')
    subprocess.run(['curl','-fL','--retry','2','-o',str(dest),recipe['url']],check=True)
PY
for n in $all; do python3 "$P/build.py" "$W" "$n" --jobs 4; done

python3 "$R/reconstruct.py" --prepare-baseline "$W/original"
python3 "$P/scope.py" "$W" --engine "$W/original"
python3 "$P/samples.py" "$W" $all
python3 "$P/observe.py" "$W" libxmp sndfile hdf5 openal assimp --engine "$W/original"
python3 "$P/controls.py" "$W" --engine "$W/original"

python3 "$R/benchmark.py" "$W" prepare
python3 "$R/benchmark.py" "$W" batch $all --jobs 3
python3 "$R/benchmark.py" "$W" match $all --jobs 2
python3 "$R/benchmark.py" "$W" single $all --jobs 2
python3 "$R/compare_exports.py" "$W" $all --jobs 2
python3 "$R/readouts.py" "$W" --jobs 2
(cd "$R" && python3 -c 'import benchmark, prestate, os, pathlib; prestate.run(pathlib.Path(os.environ["W"]))')
python3 "$R/checks.py" "$W" types semantics cpp frontend mixed

out="$W/rebuilt/evidence"
mkdir -p "$out"
python3 "$R/cache_pair.py" "$W" "$out/cache-check.tar.xz"
python3 "$R/regression_sets.py" "$out/regression.tar.xz" --work "$W/prior" --recast "$RECAST" --jobs 2
python3 "$R/evidence.py" "$W" code before project-c project-cpp control trees --out "$out"
python3 "$R/report.py" --directory "$out" --engine engine --write
python3 "$R/readings.py" --directory "$W/rebuilt" --write
```

本次采集把最终整库导出放在另一空目录，`evidence.py` 用 `--tree-run` 指向它。上面写成同一工作目录即可。两种安排都逐一核对单元、源文件、编译参数和引擎版本。新采集不会生成历史试错包。路径、计时、Clang 节点地址以及构建生成的环境描述可能随机器变化，比较时以可核验的结构与读数为准。
