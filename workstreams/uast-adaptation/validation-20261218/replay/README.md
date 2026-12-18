# 如何复核这两轮记录

先读上级目录的 `results.json`。源码包、编译器和依赖由本地工作区提供。清单与断言保存在 `../evidence/manifests-and-assertions.zip` 中，公开副本将本机的工作区及临时路径分别替换为 `/workspace` 与 `/tmp/yasa-uast-run`。两轮原始数据库摘要见 `results.json` 中的 `db_sha256`，发布副本另记为 `published_db_sha256`。复核脚本校验两份摘要各自的对应记录，无法从公开副本还原原始绝对路径。原始项目和大体积 UAST 未打包。使用相同输入重新生成时，绝对路径、单元 ID 和耗时可能变化。

## 复核已有记录

```bash
# 在本文件所在目录执行
python3 -B check-gates.py ../../yasa-uast-adapter
python3 -B check-records.py
```

`check-records.py` 检查已保存的清单、诊断计数、输入摘要、断言记录和调用/定义位置。重新验证每棵树需要重跑下方的导出。脚本中的项目名和函数名只用于测试预期，不进入转换器。项目核验脚本适用于本次每个源文件只有一个构建条目的五份数据库，不能直接套用到多配置数据库。

## 在另一个临时目录重跑

在已安装依赖、已构建配套原生提取器的工作区根目录执行。指定与 `results.json` 相同的版本，确保五个源码包在 ARCHIVES 下。以下命令测试当前代码，生成单轮数据。使用 Bash、Python 3、CMake、Ninja、GNU time 和 Node.js。请勿用 Python 的优化选项禁用断言。

```bash
export ROOT="$PWD"
export TEST_SKILL="$ROOT/workstreams/uast-adaptation/yasa-uast-adapter"
export ARCHIVES="$ROOT/artifacts/dump10m-20261207-rOK88F/projects"
export CC="$ROOT/runtime/llvm-23.1.8/bin/clang"
export CXX="$ROOT/runtime/llvm-23.1.8/bin/clang++"
WORK=$(mktemp -d)
cp "$ROOT"/workstreams/uast-adaptation/validation-20261218/replay/* "$WORK/"
bash "$WORK/build.sh"
bash "$WORK/run.sh" current leveldb re2 box2d libxml2 libgit2
python3 -B "$WORK/verify.py" current
```

`run.sh` 逐项保留严格检查的退出码。3 表示有转换缺口，允许继续检查后面的项目，但该项目未通过严格验收。编译配置、样例和断言见 `build.sh`、`expected.txt`、`verify.py`。耗时来自单次批量命令，不作性能对比。

如需按原顺序复现，使用两份独立的相同基线工作区。第一份保持基线，第二份在干净的 engine 目录应用本目录上一级的 [engine.patch](../evidence/engine.patch)，不要在已有修改的仓库重复应用。两轮共用同一 WORK 和编译数据库，各自设置 ROOT 和 TEST_SKILL，分别以 r1、r2 代替 current 运行后两条命令。最后运行 `python3 -B "$WORK/classify.py"`。该脚本仅比较本次 RE2 赋值样例的结构摘要和位置信息，未比较全部语义。复现用脚本按实测步骤整理，增加了检查失败时退出的处理。

## 本轮使用的测试命令

在 engine 中将仓库的 LLVM 23.1.8 放在 PATH 首位，运行以下命令。

```bash
export PATH="$ROOT/runtime/llvm-23.1.8/bin:$PATH"
node_modules/.bin/tsc --noEmit -p tsconfig.json
node_modules/.bin/mocha --require tsx/cjs test/c-family/parser/test-clang-uast.ts
node_modules/.bin/mocha --require tsx/cjs test/c-family/analyzer/test-clang-engine.ts \
  --grep 'shares indexed storage|writes through a templated subscript|honors prefix and postfix|keeps std::array|keeps the outer receiver|writes through a void pointer|uses the receiver type for a nested'
```
