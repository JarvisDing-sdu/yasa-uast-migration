# 如何复核 12 月 20 日的 C/C++ 结果

先看[实验记录](../论文实验记录.md)。本轮由一个智能体在已有前端上完成测试、修复和复核。没有从零接入另一种语言，也没有独立评审者给整批项目的每条数据流打分。

## 离线复核

在集成仓库根目录执行。复核需要 Python 3.10 及以上的标准库，保留断言，不用编译工具链。

```bash
S=workstreams/uast-adaptation/validation-20261220
(cd "$S/evidence" && sha256sum --check SHA256SUMS)
python3 -B "$S/replay/check_records.py"
```

[结果索引](../evidence/results.json) 可直接阅读。[记录包](../evidence/records.zip) 共用以下路径。目录里的暂存路径用占位符替换，原始摘要和脱敏后摘要分开保存。包中有小程序的两种源码、UAST、分析清单及 SARIF，开源项目只保留编译清单、指纹及检查记录，不含全部项目源码、超大树或二进制文件。

| 想核对的内容 | 记录包内的位置 |
| --- | --- |
| 哪个版本跑了什么 | `versions.json` 的 `patch_by_run`。空值对应 Engine 的 `db431928`，每个补丁单独针对同一基线，不能叠加。最终版是 `patches/final23.patch` |
| 真实项目的编译范围 | `inputs/scope.json` 是前 8 个目标，`scope21.json` 加上 meshoptimizer。`inputs/frozen.json` 记录阶段代码和断言的摘要 |
| 每个单元及其诊断 | `final23/<项目>/` 和 `finalexr/exr/`。`manifest.json` 是批量清单，`single.json` 是逐项比对，`structure.json` 解释指纹差异，`audit.json` 保存结构抽查 |
| 写入目标 | `targets.json` 按编译条目、文件、行、操作符及名称记录。按文件和行号去重。OpenEXR 的完整对照从已恢复导出的 `betaexr` 开始 |
| 21 个开发回归程序 | `samples/oracle.json`、`samples/matched23/`、`samples/tested23/`。`source` 与 `runtime` 中的函数体逐字节核对，报告行号和预期位置逐项比对 |
| 冻结后 4 个程序 | `samples/crosscheck.json`、`samples/paired-matched/`、`samples/paired-final23/`。每对仅替换一个数组名。检查脚本会验证只有一个字节不同 |
| 在实际工作区复跑 | `repeat/` 保留了在新临时目录复跑的运行参考和两组读回结果。与最终快照的四个 JSON 文件逐字节相同 |
| 回归与中间失败 | `logs/` 保存运行记录，`initial/` 保存早期断言。`logs/selection.txt` 是 71 项引擎回归的文件名和筛选表达式 |

开发时用过的样例与冻结后追加的样例分别统计。重复导出不增加独立样本数。`first_seen_after_freeze` 汇集不同阶段首次留出的目标，只用于追溯。最终结果看 `final`，同一批开发项目的前后对照用 `accepted_flags` 和 `final_development`。

## 重新运行小程序

要复现本页的修复后结果，请使用 [Engine 0abed8d](https://github.com/JarvisDing-sdu/yasa-engine/commit/0abed8dec3dfed323547a0f722b61fe162af0ead)，它已经包含 `final23.patch`。首轮修复前的版本为 [db43192](https://github.com/JarvisDing-sdu/yasa-engine/commit/db431928106a2ebbabbd9271ba003f5dc1e12efc)。集成仓库随后更新到了[第二轮最终版](../../validation-20261220-behavior/README.md#论文引用哪个版本)。运行前核对 Engine 提交，避免把新版本的结果记在旧版本名下。

以下命令从集成仓库根目录启动。先准备已经安装依赖的 Engine、Node 22 和 Python 3.14。下例使用本次机器上已经重建的原生提取器及其配套 Clang。换机器时，请先将 `LLVM_PREFIX` 指向包含头文件、共享库和 CMake 配置的 LLVM/Clang 23 开发安装，运行 `bash engine/native/clang-extractor/build.sh` 重建同版提取器，再设置下例的编译器路径。仓库的精简运行时只提供编译器和库。每次复测使用独立实验目录。

```bash
export ROOT="$PWD"
export S="$ROOT/workstreams/uast-adaptation/validation-20261220"
export N="$ROOT/workstreams/uast-adaptation/validation-20261219-perf"
export D="$(mktemp -d)"
export LLVM_PREFIX="${LLVM_PREFIX:-$ROOT/runtime/llvm-23.1.8}"
export CC="$LLVM_PREFIX/bin/clang" CXX="$LLVM_PREFIX/bin/clang++"
export PATH="$LLVM_PREFIX/bin:$PATH"
engine/native/clang-extractor/build/yasa-clang-extractor --capabilities
python3 -B "$S/replay/oracle.py" > "$D/expected.json"
python3 -B "$S/replay/samples.py" "$ROOT/engine" actual
python3 -B "$S/replay/crosscheck.py" native paired-reference
python3 -B "$S/replay/crosscheck.py" replay paired-current "$ROOT/engine"
```

本轮运行时，基线的 `src` 共 363 个文件逐个核对 Git 对象，修复版与最终工作区逐个核对。若要复现旧成绩，保持 `ROOT` 中的测试源码不变，将 `samples.py` 和 `crosscheck.py replay` 的 Engine 参数换成装好旧提取器及相同依赖的基线目录。失败时保留 `results.json`。旧版不符合预期，样例驱动会以 3 退出。

`oracle.py` 分别用 C11、C++17 运行本地样例。`samples.py` 只在这些自建程序上使用 `--dumpAST` 和带同一份测试规则的 `--dumpAllCG`，读回 `report.sarif` 的观察行。完整性和标记读回分开打分。`inherited-array-view` 仍需逐条匹配预先记录的四项诊断。其他样例出现额外诊断也不能通过。

## 重新导出真实项目

按[主要版本](../../validation-20261219-perf/replay/feedback/latest.txt)、[libdeflate](../../validation-20261219-perf/replay/feedback/dependency.txt)、[Imath](../../validation-20261219-perf/replay/feedback/further.txt) 和 [meshoptimizer](extra.md) 准备归档。`D` 下每份归档命名为 `<简称>.tar.gz`，按哈希核对后解包到同名目录。meshoptimizer 简称 `mesh`，校验值见 [mesh.sh](mesh.sh)。Imath 仅作构建依赖。需要支持 `compdb-targets` 的 Ninja、CMake 和 GNU time，磁盘应留出构建、压缩和临时输出空间，另保留至少 2 GiB。不要并发运行两个超大文件。

```bash
F="$N/replay/feedback"
bash "$F/build.sh" all deflate qhull flac glog pugixml opensubdiv leptonica
bash "$F/exr-deps.sh"
bash "$F/build.sh" all exr
bash "$S/replay/mesh.sh"
group=(deflate qhull flac glog pugixml opensubdiv leptonica mesh)
python3 -B "$S/replay/freeze.py" "$D/scope.json" "${group[@]}" exr
bash "$S/replay/round.sh" repeat "$D/scope.json" "${group[@]}"
SINGLE_JOBS=3 node "$N/replay/standalone.cjs" repeat "${group[@]}"
```

`standalone.cjs` 对任何归一化指纹差异返回非零。先确认每个项目都生成了完整的 `$D/review/repeat-single-*.json`，排除命令失败，再运行下列结构复核。仍有差异的单元按失败处理。`round.sh` 单独保存严格检查的退出码，0 表示通过导出检查，3 表示仍有转换诊断。结构抽查另见 [contracts.py](contracts.py)。

```bash
items=("${group[@]/#/repeat/}")
node "$F/structure.cjs" "${items[@]}"
python3 -B "$S/replay/audit.py" "$D/scope.json" "${items[@]}"
python3 -B "$S/replay/triage.py" "${items[@]}"

WIDE_DUMPS=1 DUMP_WORKERS=1 bash "$S/replay/round.sh" wide "$D/scope.json" exr
python3 -B "$S/replay/large.py" single wide exr
node "$F/structure.cjs" wide/exr
python3 -B "$S/replay/audit.py" "$D/scope.json" wide/exr
python3 -B "$S/replay/triage.py" wide/exr
```

### 过程中的例外

- FLAC 最初有 29 个 C 条目被浮点选项拦下。仅增加编译选项支持后再算同输入的转换差异。Qhull 旧版有两个单元在批量复用与单文件解析之间仍有绑定差异。修复后这两处不再出现。
- OpenEXR 第一次三进程尝试遇到临时空间配额，未计分。首次完整单进程结果为 133/135。改用分块输出后两个大单元均导出，逐一核对 `dwaLookups.h` 中五张表。两份大树分别为 625,068,548 和 734,447,155 字节。两次位置遍历的对照为 166,894 → 1,947 ms 及 156,220 → 1,739 ms，最终版复测为 1,981 和 2,401 ms。三个阶段的归一化指纹一致。这里只记录 `dumpLocationMs`，不能推算整体加速倍数。
- 中间批次 `beta21` 在脚本更新时发生 shell 错误，日志保留。最终结果由冻结后的 `final23` 和 `finalexr` 重新产生。meshoptimizer 初版抽查假定函数最后一项必为返回语句，未考虑析构清理。复核改为同时核对清理动作与返回值，见 `initial/contracts-mesh.py` 和 `replay/contracts.py`。
- 一次解析器回归仍把 `true` 到整数的下标提升视作未知。修订测试后要求保留布尔转换并精确绑定元素，同时保留浮点、窄化等反例。最终完整解析器测试 426 项、选定的引擎回归 71 项通过，原生元数据检查和 TypeScript 类型检查通过。
