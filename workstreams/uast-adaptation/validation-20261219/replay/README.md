# 怎样复核 12 月 19 日的结果

[论文实验记录](../论文实验记录.md) · [预期行为](expect.md) · [源码版本及摘要](sources.txt) · [归档结果](../evidence/results.json)

## 只查已保存的数字

在迁移仓库根目录运行以下命令。只需 Python 3.10 或更新版本。

```bash
python3 -B workstreams/uast-adaptation/validation-20261219/replay/check_records.py
```

程序检查 [records.zip](../evidence/records.zip) 的摘要、归档内的编译数据库、单元清单、命令检查结果、诊断统计、函数抽查结果、调用和定义记录。归档还保存了 11 段 Clang 原树、`engine.patch` 以及测试日志。公开副本把本机项目路径和临时目录换为 `/workspace` 和 `/tmp/yasa-run`。原编译数据库与公开副本分别记录摘要。归档没有保存全部 UAST，重新执行结构断言需要重新导出。

## 重做真实项目验证

使用已配置的 Linux 工作区。原环境为 Clang 23.1.8、Node.js 22.22.1、CMake 4.2.3 和 Ninja 1.13.2。需有 Engine 的 Node 依赖、UAST、配套的原生提取器、系统头文件、zlib、libpng、GNU time 与足够的临时空间。运行目录宜有 10 GiB 以上可用空间。使用相同的编译器与配套提取器，核对 `results.json` 中的摘要。

旧版是 Engine `c0a789d`。新版为同一提交加 [归档](../evidence/records.zip) 内的 `engine.patch`。若工作区已经有这些修改，直接使用，切勿重复应用补丁。若从干净基线复现，在独立实验副本中先用 `git apply --check` 核对再应用。旧版脚本通过 `git archive` 单独取出基线源文件，两版共用同一组依赖和原生提取器。脚本不切换当前分支。

```bash
set -eu
export ROOT="$PWD"
R="$ROOT/workstreams/uast-adaptation/validation-20261219/replay"
export D="$(mktemp -d /tmp/ccpp-validation.XXXXXXXX)"
export PATH="$ROOT/runtime/llvm-23.1.8/bin:$PATH"
export CC="$ROOT/runtime/llvm-23.1.8/bin/clang"
export CXX="$ROOT/runtime/llvm-23.1.8/bin/clang++"
bash "$R/fetch.sh"
bash "$R/build.sh"
bash "$R/baseline.sh"
bash "$R/run.sh" before recast zxing geographic
python3 -B "$R/verify.py" before recast zxing geographic
bash "$R/run.sh" after recast zxing geographic haru xlsx taglib bullet
python3 -B "$R/verify.py" after
python3 -B "$R/compare.py"
python3 -B "$R/facts.py"
```

`run.sh` 运行统一入口 `--language c-cpp --dumpAllAST`，并用 Skill 的 `check_dump.py --strict` 核对每棵树。严格检查返回 3 表示存在部分转换，单列保存并继续取证。返回 0 的只有两个纯 C 项目。清单中 `semantic_assertions` 表示该脚本没有检查语义，另由 `verify.py` 调用 `--dumpAST` 并运行 `witnesses.py`。每个源文件在这组输入里只有一条命令，脚本会拒绝重复的源路径。多个配置共用同一源文件的项目需要另行按命令身份匹配。

`compare.py` 核对同配置下的目标节点和调用记录。它检查的是开发集已经发现的问题，不能用于评估发现新问题的能力。`facts.py` 在原编译参数基础上取出用于阅读的 AST 片段。它不参与打分。

## 不能省略的三个构建差异

- ZXing-C++ 默认启用预编译头，首轮读取数据库时因不支持 `-Xclang -include-pch` 而中止。两版都改用 CMake 的 `CMAKE_DISABLE_PRECOMPILE_HEADERS=ON` 重新构建。仍执行宏和头文件预处理。没有验证默认预编译头配置。
- libxlsxwriter 的构建文件将版本号放在 `REQUIRED` 后，CMake 4 会当成组件。仅在临时源码副本中调整 `find_package` 的参数顺序，未改 C 源文件。校验值对应原始压缩包。
- Bullet 选取并构建 `BulletCollision` 目标，按目标名从全库编译数据库取出 97 条命令。结果限于这一目标。其他项目按所列 CMake 配置的完整编译数据库核对。

## 单测与归档

在上述环境中执行以下命令。此次有 114 项 Clang 转换单测、4 项中性标记的消费端测试通过，TypeScript 类型检查通过。首次沙盒运行有一项错误文本检查获得空输出，已在主机环境重跑完整转换套件。这四项消费端测试使用合成输入，未对七个项目做真实链路评分。

```bash
(
  cd "$ROOT/engine"
  node_modules/.bin/tsc --noEmit -p tsconfig.json > "$D/types.log" 2>&1
  node_modules/.bin/mocha --require tsx/cjs test/c-family/parser/test-clang-uast.ts > "$D/suite.log" 2>&1
  node_modules/.bin/mocha --require tsx/cjs test/c-family/analyzer/test-clang-engine.ts \
    --grep 'nested subscript|selected conditional arm|owning array|indexed storage|value label|overwritten|neutral' > "$D/neutral.log" 2>&1
  git diff --binary c0a789db3c1063a0c91d8bc1862d4f0744ea36c3 -- src/engine/parser/c-family/clang-uast.ts \
    src/engine/analyzer/c-family/c/c-analyzer.ts test/c-family/parser/test-clang-uast.ts \
    test/c-family/analyzer/test-clang-engine.ts > "$D/engine.patch"
)
python3 -B "$R/collect.py" "$D/replication"
```

每次复跑使用新目录。编译路径、单元 ID、计时与序列化摘要可能变化。部分任务并行执行，原始耗时只用于追查运行记录，不用于工具性能排名。
