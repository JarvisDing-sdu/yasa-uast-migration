# 怎样复核这组行为实验

从集成仓库的根目录执行。这里有两次独立存档。[第一份](../README.md)记录 Engine `906c7a8` 到 R8 的指针与引用实验。[第二份](../opensubdiv/README.md)记录 R8 到 R9 的真实头文件实验，并在 R9 上复测前一份里的程序和项目。R8、R9 是工作区快照编号。

## 1. 只核对已保存的证据

使用 Python 3.12 或以上版本，保留断言。保留同一工作流下 `validation-20261220-behavior/replay` 目录，它提供共用的归档读取、编译参考和观察器代码。下面两条命令无需安装 Engine 或编译器，不执行归档中的程序。

```bash
X=workstreams/uast-adaptation/validation-20261220-references
python3 -B "$X/replay/verify.py"
python3 -B "$X/opensubdiv/verify_open.py"
```

- [verify.py](verify.py) 从原始归档重新生成逐行数据，与 [CSV](../evidence/cases.csv)、[离线页面](../examples.html)和[统计](../evidence/summary.json)比对。还核对每组实测的版本和 30 个故意破坏记录的反例。
- [verify_open.py](../opensubdiv/verify_open.py) 复查头文件驱动、调用目标、四个换位对照、R9 的重复测量和九个构建目标。逐位置读数在 [readings.csv](../opensubdiv/evidence/readings.csv)，补充对照在 [summary.json](../opensubdiv/evidence/summary.json) 的 `permutations` 下。
- 两次归档分别有 [第一份校验和](../evidence/SHA256SUMS)和[第二份校验和](../opensubdiv/evidence/SHA256SUMS)。每个压缩包还含成员文件摘要。核查时不要传 `--write`，该选项用于归档时重新生成统计视图。校验和用于检查证据是否发生变化，不能单独证明实验具有代表性。

如果同时拥有 Engine 基线提交对象和 R8 或 R9 源码，可以追加下面的命令。它在内存中按基线逐份重建改动，核对本地 `src` 下全部 TypeScript 文件和两个测试文件，并另报原生提取器二进制是否相同。不会切换分支。

```bash
python3 -B "$X/replay/verify.py" --engine engine
```

[changes.patch](../opensubdiv/evidence/changes.patch) 对应 R9，含新增的 `storage-location.ts`。R8 及中间快照位于 [development.tar.xz](../evidence/development.tar.xz) 的 `r8.patch` 等文件。所有补丁独立基于 `906c7a83d9d86c63c96412b69767f89b6cb47a0d`，只在相应的干净基线副本上使用其中一份。当前工作区已含 R9 时可以直接验证。

## 2. 重新编译和运行

实测环境为 Linux、Node 22.22.1、Clang 23.1.8、GCC 15.2.0、Python 3.14.4。需要已安装 Engine 的 Node 依赖、tsx、可执行的 [Clang 原生提取器](../../../../engine/native/clang-extractor/README.md)。如果 LLVM 不在本地默认路径，把 `LLVM_PREFIX` 指向已安装的版本。每次运行使用新目录。复现机器的构建路径或二进制可能不同，比较时应保留新摘要。

```bash
export ROOT="$PWD"
export X="$ROOT/workstreams/uast-adaptation/validation-20261220-references"
export LLVM_PREFIX="${LLVM_PREFIX:-$ROOT/runtime/llvm-23.1.8}"
export CC="$LLVM_PREFIX/bin/clang" CXX="$LLVM_PREFIX/bin/clang++"
export PATH="$LLVM_PREFIX/bin:$PATH"
export BEHAVIOR_JOBS=2
WORK=$(mktemp -d)
```

### 先测 12 个分支样例

```bash
python3 -B "$X/replay/matrix.py" "$WORK/small" --engine engine --groups paths
python3 -B "$X/replay/dumps.py" "$WORK/small" "$WORK/small/export8" --engine engine --groups paths
```

要测 137 个程序，去掉两处 `--groups paths` 并改用新目录。`export8` 是归档里的输出子目录名，两版一致，实际版本由文件摘要确定。

```bash
python3 -B "$X/replay/matrix.py" "$WORK/all" --engine engine
python3 -B "$X/replay/dumps.py" "$WORK/all" "$WORK/all/export8" --engine engine
python3 -B "$X/replay/regression.py" "$WORK/legacy" --engine engine
```

[matrix.py](matrix.py) 会先编译运行生成参考读数，再分别对照普通 Worker 和带观察器的临时副本。每轮都使用 `--language c-cpp --astBackend clang`。`auto` 和 `--nativeExtractor off` 分别检查原生提取和 Clang 命令行提取，清单会记录实际使用的方式。双输入样例核对两个执行结果按行合成的集合。`null` 表示无法确定，按未吻合计。[dumps.py](dumps.py) 对照单文件、批量和 Worker 输出。[regression.py](regression.py) 独立复测上一轮 303 组构建，允许按 15 组一批恢复已完成且版本一致的记录。

### 再测 OpenSubdiv 的原始头文件

准备 OpenSubdiv `v3_6_0` 的源码压缩包，顶层目录为 `OpenSubdiv-3_6_0`，将环境变量 `ARCHIVE` 设为其本地绝对路径。脚本要求压缩包 SHA-256 为 `bebfd61ab6657a4f4ff27845fb66a167d00395783bfbd253254d87447ed1d879`，只读入预先指定的六个头文件。下面的 `after.py` 和 `permutation.py` 要求 R9 源码。实验的主对照先运行六个驱动，额外四个换位对照单独验证。

```bash
python3 -B "$X/opensubdiv/experiment.py" "$WORK/before" --archive "$ARCHIVE"
python3 -B "$X/opensubdiv/after.py" "$WORK/before" "$WORK/after" --engine engine
python3 -B "$X/opensubdiv/permutation.py" "$WORK/swap" --archive "$ARCHIVE" --engine engine
```

若另有与归档摘要一致的 R8 副本和原生提取器，可用 `experiment.py "$WORK/before" --engine "$ENGINE_R8"` 对同一批已生成的驱动测旧版。R9 的读数按调用行号逐项核对。`partial` 与观察值是否吻合分别判定。`--dumpAST` 只检查树，观察读数需运行分析器。

### 九个构建目标和测试套件

[九项目准备和导出说明](../../validation-20261220/replay/README.md#重新导出真实项目)给出相同的源码、构建范围和脚本。真实项目的 SHA、编译条目、批量清单、逐个导出摘要、结构差异与逐位置诊断保存在 [projects.tar.xz](../opensubdiv/evidence/projects.tar.xz)。本轮八个目标标记为 `refs9`，OpenEXR 使用 `refs9wide`，单进程导出并核对两份大型查找表。九项目的原始源码包、编译产物和所有大树均未装进证据包。离线核查可以核对保存的清单、摘要及结构断言，重新检查整棵大树需要重新导出。

以下是 R9 单元与集成回归使用的范围。需要把 `YASA_TEST_CLANG_PLUGIN` 指向已构建的 [Clang 项目插件](../../../../engine/native/clang-project-ast/CMakeLists.txt)。依赖不全时，应单独记录跳过项。

```bash
(
  cd engine
  export YASA_TEST_CLANG_COMPILER="$CC" YASA_NATIVE_TEST_CLANGXX="$CXX"
  export YASA_NATIVE_TEST_HELPER="$PWD/native/clang-extractor/build/yasa-clang-extractor"
  npm run typecheck
  node_modules/.bin/mocha --require tsx/cjs --timeout 300000 --reporter dot 'test/c-family/parser/test-*.ts'
  node_modules/.bin/mocha --require tsx/cjs --timeout 300000 --reporter dot \
    test/c-family/analyzer/test-clang-engine.ts test/c-family/analyzer/test-c-expression-semantics.ts \
    test/engine/branch-value-join.test.ts test/c-family/analyzer/test-branch-coverage.ts \
    test/callargs/{test-callargs,test-anonymous-callback-nodehash,test-callback-model}.ts
)
```

## 3. 哪些运行没有计入结果

- 真实头文件的首次驱动试跑因入口数量假设不成立被排除。旧入口数、试跑源码和已有读数保存在 [r8.tar.xz](../opensubdiv/evidence/r8.tar.xz) 的 `pilot/`。更改验收条件后，逐一核对观察调用来自 `main`，原生输出与首次试跑相同。
- OpenEXR 有一轮 135 项中 134 项成功，`ImfDwaCompressor.cpp` 报写入错误 `-122`。该轮标为 `refs9quota`，单列在 `projects.tar.xz`，没有和后续完整批次拼接。此前 R5 的中断记录另存于第一份归档。
- 同期 Analyzer 测试、303 组回归和 137 个程序的矩阵运行均有中断。前两者的日志有写入错误，矩阵只记录到非零退出，原因未单独确认。保留 `quota-*.log`，压缩已完成实验的临时大文件后重跑。完整批次和历史日志见 [regression.tar.xz](../opensubdiv/evidence/regression.tar.xz)。
- 八个项目的第一次单文件指纹检查报告 15 处差异，原始退出码为 1。保留 Qhull 的 8 处与 glog 的 7 处，逐个对照声明和引用绑定后结构检查通过。两个输出的原始字节没有被认定为相同。
