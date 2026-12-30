# 如何复核六个库的 UAST 和读数

[实验结果](../README.md)　·　[逐条对照](../readings.html)　·　[编译版本与参数](projects.json)　·　[检查范围与预期](plan.json)

## 离线复核

在迁移仓库根目录运行。使用带 `compression.zstd` 的 Python 3.14，保留断言。脚本复用同级 `validation-20261220-behavior`、`validation-20261220-references`、`validation-20261221`、`validation-20261221-branches`、`validation-20261221-semantics` 及 `yasa-uast-adapter/scripts` 的工具。HTML 可单独打开。

```bash
V="$PWD/workstreams/uast-adaptation/validation-20261221-new-projects"
R="$V/replay"
(cd "$V" && sha256sum --quiet -c SHA256SUMS)
python3 -B "$R/test_checks.py"
python3 -B "$R/results.py"
python3 -B "$R/header_report.py"
```

- [主体包](../evidence/measurements.tar.xz)保存 2,050 份文件。`results.py` 复核输入摘要、构建日志、单元标识、原树检查、各组操作、样例运行与静态读数，重算 `summary.json` 和三张 CSV。默认逐字节比较。`--quick` 跳过重新归一化观测组和对照组的分析产物。
- [头文件包](../evidence/headers.tar.xz)保存 29 份文件，用主体包摘要绑定版本。`header_report.py` 核对重复导出的 C 单元、作用于头文件的行标记和函数体位置，重算 `headers.json`、`header-lines.csv`、`header-units.csv` 和 `header-gaps.csv`。
- 两个包均有逐文件散列清单。保留了代表单元的完整树、抽查的 Clang 子树、预处理片段、全量逐单元摘要、提取的操作和读数。没有保留六个源码目录或上千棵完整树。离线复核能验证记录与计算一致，重新抽取全部节点需重建。
- `test_checks.py` 有 16 项测试。反例只在内存中改动，含交换写入两侧、后缀改前缀、同名调用指向错误声明、文件行号错配、顺序变化及模板名称重复。页面与冻结的表格一起检查。

## 为什么这些比例不同

**项目范围。** 按 CMake 的对象目标选单元，先验证构建成功和对象文件，再用编译命令生成标识。HDF5 选 349 / 353，OpenAL Soft 选 92 / 102，Assimp 选 232 / 247。未选项属于其他目标。OpenAL 初次构建报 `uint8_t` 未声明，正式一轮给 C++ 编译加入 `-include cstdint`，两侧共用。部分早期导出遇到临时空间不足，清掉本轮未完成的产物后重新执行，保留最终完整记录。压缩、重试和并发会干扰耗时，本轮不做速度排名。

**逐树比较。** `inspect_trees.py` 检查每份 JSON 与原命令、源文件、编译目录、根节点和诊断的对应关系。比较 `--dumpAllAST` 和 `--dumpAST` 时，只消除三项计时和地址数值变化，保留标识之间的共享关系。现版 898 / 940 一致。Assimp 的 42 份有差异，其中 21 份只涉及表达式等节点的标识复用，另 21 份还涉及需核对的声明或候选标识。隔离版 Jolt 仅 2 / 138 严格一致，136 份有内容差异，其中 104 份的符号排列也有变化。这些差异单元的五类主文件操作集合与修饰后符号名的多重集均一致，仍不能宣称整棵树等价。

**主文件。** `clang_sites.cpp` 用 Assimp 随附的 RapidJSON 流式读取另一条 Clang 命令的 JSON。保留原编译参数，将编译动作替换为 `-fsyntax-only -Xclang -ast-dump=json`。只取区间两端直接位于主文件的显式节点。直接调用要求能从 `CallExpr` 取得指向函数声明的简单引用。`census.py` 独立读取 UAST，按单元、起始行、种类、名字或操作符合并。同一行同名重复调用只算一组。分母是符合条件的 Clang 组，未计算多报率。Clang 也参与了 YASA 前端，因此这项对照只检查转换保留情况。

**头文件。** 在发现 Assimp 的 `operator[]` 异常后追加。`header_bodies.cpp` 另查已冻结的项目目录内的头文件，含目录内随附的依赖和生成头。限有名字、直接带 `CompoundStmt`、左右大括号直接写在同一文件中的显式函数。逐字节核对括号偏移和行号，排除来自宏的括号。`read_headers.py` 从 UAST 的函数体位置和函数名提取对应项。按文件和起始行分组，至少有一个同名函数体才算该行对齐。不同模板实例和同一行的多个函数可能合并。严格按名字统计另列，见 `headers.json` 各项目顶层字段。`lines` 字段是报告使用的起始行口径，`header-lines.csv` 每个位置保留可用的命中及缺失样例。独立位置按项目内文件和行号去重。

第一轮为节省空间已清理三个 C 库的批量原树。补查时重新按原配置调用 `--dumpAllAST`，616 个单元的归一化树均与第一轮相同。其余用原树。`marker_rows.cjs` 重放原编译参数下的依赖收集与预处理，用仓库的 `decodeLineMarkers` 判定文件归属。单独核对 228 个 Assimp C++ 单元时，`headers.py` 还检查了 `color4.inl` 两个重载的签名、函数体和包含链。行标记关联可帮助定位原因，未逐个修复所有缺失。

**运行行为。** `samples.py` 直接包含库源码或头文件。以原目标参数及后加 `-O0` 两次编译运行，要求结果都等于预期。`observe.py` 用 `--dumpAllCG` 与空来源、空汇聚配置运行现有 Analyzer，在临时 Worker 副本的 `buildCallArgs` 中只读取已经算出的值。对照原 Worker，检查清单、UAST、图和 SARIF 的归一化结果。24 个真实函数小程序含隔离版 3 个，另有 42 个对照各跑两种提取方式，共 108 对。`prestate.py` 事后为 14 个程序补测调用前读数。`values.csv` 中 `changed`、`unchanged`、`other` 分别表示应改变、应保持和不能前后配对。`unknown` 单列。未测真实应用的完整执行路径。

## 从源码重新采集

本轮在 Linux 上使用 Clang 23.1.8、CMake 4.2.3、Ninja 1.13.2、Node 22.22.1 和 Python 3.14.4。使用 Engine 基准 `4741f786` 加上[上轮本地改动](../../validation-20261221-semantics/evidence/changes.patch)，UAST 为 `6f10528f`。需要相同的本地依赖、`tsx` 和已构建的原生提取器。367 个 TypeScript 文件与提取器的组合摘要为 `7fd1e3446fecebb4a3e2659b69c7d7dea5daa7a0b93ecc3479dc14bb7ed9982c`。脚本先核对固定输入和版本。切换到其他版本需另立实验，不能用历史数据替换。

以下 Bash 命令从仓库根目录运行。请选空间充足的独立工作目录。脚本每阶段检查剩余空间，低于 2,100 MiB 时中止。构建和导出使用同一台机器的依赖，环境相异可能导致目标数不同。

```bash
set -euo pipefail
V="$PWD/workstreams/uast-adaptation/validation-20261221-new-projects"
R="$V/replay"
export PATH="$PWD/runtime/llvm-23.1.8/bin:$PATH"
export CC="$(command -v clang)" CXX="$(command -v clang++)"
W="$(mktemp -d /tmp/yasa-validation-XXXXXXXX)"
export TMPDIR="$W"
all="libxmp sndfile hdf5 openal assimp jolt"
python3 -B - "$R/projects.json" "$W" <<'PY'
import json, subprocess, sys
from pathlib import Path
for n, meta in json.loads(Path(sys.argv[1]).read_bytes()).items():
    dst = Path(sys.argv[2]) / (n + '.tar.gz')
    subprocess.run(['curl', '-fL', '--retry', '2', '-o', str(dst), meta['url']], check=True)
PY
for n in $all; do python3 -B "$R/build.py" "$W" "$n" --jobs 4; done
python3 -B "$R/scope.py" "$W"
python3 -B "$R/export.py" "$W" libxmp sndfile --workers 4
python3 -B "$R/export.py" "$W" hdf5 openal --workers 3
python3 -B "$R/export.py" "$W" assimp jolt --workers 2
python3 -B "$R/export.py" "$W" jolt --isolated --workers 2
python3 -B "$R/inspect_trees.py" check "$W" $all --jobs 2
python3 -B "$R/inspect_trees.py" single "$W" libxmp sndfile hdf5 openal assimp --jobs 2
for mode in check single; do
    python3 -B "$R/inspect_trees.py" "$mode" "$W" jolt --isolated --jobs 2
done
python3 -B "$R/census.py" "$W" $all --build --jobs 2
python3 -B "$R/identity_check.py" "$W" $all --jobs 2
python3 -B "$R/occurrences.py" "$W" $all
python3 -B "$R/headers.py" "$W" --jobs 2
python3 -B "$R/focus.py" "$W"
python3 -B "$R/clang_reference.py" "$W" $all
python3 -B "$R/samples.py" "$W" $all
python3 -B "$R/observe.py" "$W" $all
python3 -B "$R/anchors.py" "$W" $all
python3 -B "$R/controls.py" "$W"
python3 -B "$R/prestate.py" "$W"
python3 -B "$R/capture.py" "$W"
python3 -B "$R/results.py" --run "$W" --write
python3 -B "$R/export.py" "$W" libxmp sndfile --workers 4 --repeat
python3 -B "$R/export.py" "$W" hdf5 --workers 3 --repeat
python3 -B "$R/read_headers.py" "$W" $all --jobs 2
python3 -B "$R/marker_check.py" "$W" $all
python3 -B "$R/header_report.py" --run "$W" --pack --write
python3 -B "$R/results.py" --run "$W"
python3 -B "$R/header_report.py" --run "$W"
```

`--run "$W"` 将新证据和结果放在临时目录，不覆盖本报告。`--isolated` 仅对 Jolt 的临时副本添加 `-ffp-model=precise`、`-mlzcnt`、`-mf16c` 和 `-mfpmath=sse` 的参数许可，参数原样传给 Clang。各表中 `run=base` 是原版本，`run=trial` 是单独对照。两个版本的单元标识相同，汇总时必须先区分版本。
