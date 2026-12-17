# 复核与重跑

从 `workstreams/c-family/xast-values` 运行。离线核验只需 Python 标准库，实测 Python 3.14.4、Linux x86_64。请保留同级的 `yasa-c-extension/benchmark/value-flow`。它提供原版 C11 的 72 个评价项、输入协议和公共评分代码。

## 1　先核对现有数据

```bash
python3 -B assess.py check
python3 -B assess.py verify evidence
python3 -B -m unittest
python3 -B verify_evidence.py
python3 -B verify_retest.py evidence/retest/6e6a17a
python3 -B verify_more.py
python3 -B matrix.py --check
python3 -B review.py dist/复核.html
```

有现成出卷文件时，执行 `python3 -B verify_evidence.py --package dist/v1`。它按密钥重新生成每个成员的预期字节，核对两个压缩包、密钥和文件校验和。完整评审工具包还带有 `CHECKSUMS.sha256`，在解压根目录执行 `sha256sum --check CHECKSUMS.sha256` 可逐文件检查。校验和验证内容的一致性，不能证明发布者身份。

## 2　重新运行题库和出卷

需要支持 C11、C++20 的 Clang 和 GCC、线程库及标准库。主构建用系统 Clang 21.1.8、GCC 15.2。后续命令共用一个新的临时目录。若空间不足可以先只运行第 1 节。

```bash
work=$(mktemp -d)
python3 -B assess.py audit "$work/reference" --jobs 4
python3 -B assess.py verify "$work/reference"
cmp evidence/observations.csv "$work/reference/observations.csv"
python3 -B assess.py export "$work/paper" --reference "$work/reference" --jobs 4
python3 -B verify_evidence.py --package "$work/paper"
```

只向答题方提供 `exam.zip`。评分示例见[首页](README.md)。`key.json` 跟随本次出卷，重新出卷后不能混用旧密钥。若只需本地公开编号模板，可执行 `python3 -B assess.py template --language cpp > "$work/cpp.csv"`。公开编号评分省略 `--key`。报告与答卷都应保存，避免只留百分数。

`family.py` 合并三个来源并核对冻结版本。`build.py` 为每个构建配置生成调用驱动，分别编译 C 与 C++，三种顺序调用所有测试函数。`assess.py` 比较八个返回值及其判定，`shipping.py` 拆题、匿名化并重编两种发行形式。`grade.py` 复用原版评分逻辑，并增加 C/C++ 分项、来源、错题路径和 Markdown 报告。

附加实验不改变主分。`stress.py` 还需要仓库的 LLVM 23.1.8。

```bash
python3 -B portability.py "$work/standards.json" --jobs 4
python3 -B stress.py "$work/reference" "$work/stress.json" --jobs 4
python3 -B -m unittest discover -s ../yasa-c-extension/benchmark/value-flow
```

## 3　用仓库内 YASA 核对 UAST

下面需要完整工作区，含 `engine`、`uast`、安装好的 Node 依赖、`engine/native/clang-extractor/build/yasa-clang-extractor` 与 `runtime/llvm-23.1.8/bin`。本次使用 Node 22.22.1。记录时 Engine、UAST 均有本地改动，复现时要比较[源文件与二进制摘要](evidence/projects/summary.json)，只对照提交号不够。

[astcheck.py](astcheck.py) 从编译数据库分批执行下述命令。该段是命令格式，变量由脚本按实际目录设置。默认不传 `--nativeExtractor` 会自动选择并允许回退。本报告指定 `required` 隔离原生路径，`off` 只使用 Clang 命令行路径。两者都使用 Clang 后端。

```bash
node --import tsx src/main.ts --language c-cpp --dumpAllAST \
  --sourcePath "$source" --compileCommands "$database" --report "$report" \
  --astBackend clang --nativeExtractor required --workerCount 3
```

直接运行以下脚本可建立临时编译数据库、检查每条编译记录并汇总。`--strict` 可额外要求无转换诊断。通常模式如实保留 `partial_conversion`、失败及未知字段，导出成功只代表有可用的 `CompileUnit` 根节点。

```bash
python3 -B check_trees.py "$work/native" --backend required
python3 -B check_trees.py "$work/cli" --backend off
python3 -B check_trees.py "$work/exam-trees" --exam "$work/paper/exam"
python3 -B diagnose.py "$work/paper/exam" "$work/exam-trees" "$work/contexts"
python3 -B boundaries.py "$work/boundaries.json"
python3 -B cpp_contexts.py "$work/cpp-contexts.json"
python3 -B lvalue_cases.py "$work/lvalues.json"
python3 -B integer_cases.py "$work/integers.json"
```

`diagnose.py` 需要同一份试卷对应的 `functions.csv`、`diagnostics.json` 和密钥。发行包保留匿名试题的汇总与按公开题号还原的诊断记录。一次真实重跑应从出卷到统计配套执行。

要检查自动选择模式和匿名重编号，可在同一目录下再出一份卷。两份卷须有独立密钥。以下步骤使用上一段的合并版原生记录和第一次拆卷记录。

```bash
python3 -B assess.py export "$work/reissue" --reference "$work/reference" --jobs 4
python3 -B check_trees.py "$work/auto-group" --backend auto --workers 2
python3 -B check_trees.py "$work/auto-exam" --backend auto --exam "$work/reissue/exam" --batch 32
python3 -B compare_papers.py "$work/exam-trees" "$work/paper/key.json"   "$work/auto-exam" "$work/reissue/key.json" "$work/auto-group" "$work/auto.json"   --reference "$work/native"
```

如需复核函数体对照，以下三份原始树仅在临时目录保留。`semantic_review.py` 只对合并版同一个编译单元里的声明标识做相等性比较，不跨进程比较编号。

```bash
python3 -B contrasts.py "$work/diffs/native" --debug "$work/bodies/native"
python3 -B contrasts.py "$work/diffs/cli" --backend off --debug "$work/bodies/cli"
python3 -B contrasts.py "$work/diffs/exam" --exam "$work/paper/exam" --debug "$work/bodies/exam"
python3 -B semantic_review.py "$work/diffs" "$work/bodies" "$work/projections"
```

## 4　重新构建真实项目

[首批 16 个项目](real/projects.json)和[追加 4 个项目](real/heldout.json)都记录仓库、版本、源码归档 SHA-256、构建选项与目标。使用 CMake 4.2.3、Ninja 1.13.2、Clang 23.1.8，需具备各项目依赖和系统开发库。测试机有 zlib 开发库。出于体积考虑，交付物没有复制第三方源码、构建产物或原始大树。

```bash
mkdir -p "$work/src-archives"
python3 -B projects.py "$work/src-archives" --urls
python3 -B heldout.py "$work/src-archives" --urls
```

前两条脚本指令只输出下载命令。核对并取得列表中的归档文件后，构建时会先验 SHA-256。可给 `projects.py` 加 `--projects zlib fmt` 做小规模复核，后续全量核验需要完整目标。原有目录不会被复用或覆盖。

```bash
python3 -B projects.py "$work/src-archives" --work "$work/buildA" --out "$work/projects"
python3 -B heldout.py "$work/src-archives" --work "$work/buildB" --out "$work/heldout"
python3 -B api_checks.py "$work/buildA" "$work/api.json" --summary "$work/projects/summary.json"
python3 -B client_trees.py "$work/buildA" "$work/clients.json" --summary "$work/projects/summary.json"
python3 -B heldout.py --api "$work/buildB" "$work/api-extra.json" --summary "$work/heldout/summary.json"
python3 -B heldout.py --clients "$work/buildB" "$work/clients-extra.json" --summary "$work/heldout/summary.json"
python3 -B retry_sample.py "$work/buildB" "$work/heldout" "$work/sample.json" --per-group 2
```

每个目标调用 `ninja -t compdb-targets`，用目标实际依赖的对象文件核对 `compile_commands.json`。编译指令记录包含路径，因此不同目录中的记录 ID 可能不同。追加项目可再次用新目录重建，然后执行 `python3 -B repeat_projects.py "$work/heldout" "$work/repeated" "$work/repeat.json"`。脚本核对编译数据库去掉本机目录后的摘要，要求每个文件只有一个配置，再逐文件对照结果。多配置项目禁止按文件名合并。

真实库接口的独立预期见 [首批](real/expected.json) 和 [追加](real/heldout-expected.json)。`verify_more.py` 逐一重算文中展示的公式与八个期望值，避免说明与向量不符。调用方以两种编译器和两档优化链接到同一套已构建库。`client_trees.py` 仅识别自编样例中的固定单行写法。

### 4.1　复核 Engine #19 的导出结果

YASA 的 C/C++ 统一入口日常默认使用自动模式。强制原生模式用于确认提取器本身能够完成导出。这里的项目评测脚本沿用旧基线，默认强制原生。两种方式都使用 Clang。单独关闭原生提取器时，Clang 通过命令行输出 AST。

从干净的 Engine `6e6a17a` 或相同文件树的 `6c03d91` 开始。使用上面的 LLVM 工具链和[提取器构建说明](../../../engine/native/clang-extractor/README.md)，核对[实测版本和文件摘要](evidence/retest/6e6a17a/environment.json)。本次使用第 5 节的 `replay.build` 构建未附加补丁的源码副本。旧版两份实验补丁已合入，无需重复应用。

先按第 4 节跑两个构建清单，再用下列命令复测 45 个边界样例和 19 个完整目标。RocksDB 自动模式沿用第 4 节的 8 个样本。复测时 RocksDB 强制原生每批 16 个单元，其他项目每批 32 个，每批 3 个工作进程。不同项目有并行运行，记录的耗时不用于比较性能。

```bash
python3 -B boundaries.py "$work/boundaries-full.json" --strict --extended
python3 -B projects.py "$work/src-archives" --native-extractor auto --out "$work/projects-auto"
python3 -B heldout.py "$work/src-archives" --native-extractor auto --projects openjpeg zstd onetbb --out "$work/heldout-auto"
```

本次复测复用了同一批构建目录。重新构建后，先核对规范化编译数据库摘要，再按数据库顺序及相对文件名对齐，保留同一源文件的不同配置。两种模式在 19 个完整目标上产生的逐单元 CSV 字节相同，两个汇总各自记录 SHA-256，CSV 只保存一份。第 1 节的 `verify_retest.py` 可离线核对版本记录、边界样例、逐单元表和汇总。历史证据仍保留在原位置。

## 5　隔离副本验证（仅适用于旧工作区的实验）

本步骤可选。`headers` 指向同时包含 `clang/AST/ASTContext.h` 与 `llvm/Support/JSON.h` 的 LLVM 23 头文件根目录。复测环境为 Linux x86_64。[版本清单](evidence/experiment/build.json)记录了实际开发包与本地编译器。二者同属 23.1.8，开发包与运行时的构建日期不同。对照与验证副本使用相同头文件。

```bash
python3 -B replay.py "$headers" "$work/rebuild" --build "$work/buildA" --reference "$work/projects"
python3 -B check_flags.py "$work/buildB" "$work/heldout" "$work/flags"
python3 -B combined.py "$headers" "$work/buildA" "$work/buildB" "$work/combined" --evidence "$work"
```

`replay.py` 重建未改副本与第一组调整的副本。`check_flags.py` 只复测 oneTBB。`combined.py` 在同一份临时副本上应用两份调整，重跑两个目标清单。三个脚本均不改工作区 Engine。对照的对象是每条编译记录是否导出、状态和诊断计数，不能证明整棵树的每个节点等价。结果使用摘要去重，完全相同的表不会重复存放。

本次合并验证中的 RocksDB 第一次运行完成导出后，汇总器把内存中的空键与 JSON 中的字符串键直接比较，导致校验失败。[原始总数](evidence/experiment/combined/first-run.json)单独保留。脚本已改为核对序列化后的记录。随后用相同编译数据库和相同摘要的提取器、选项处理及节点筛选代码重跑。复测按每批 16 个单元、最多三批并行，每批三个工作进程。343 个单元的总数、根节点数、语法诊断数、转换诊断单元数和条数都与首次记录相同。这两次的耗时不可直接比较。

## 6　生成评审工具包

如本地没有 `dist/v1`，先按第 2 节用 `dist/v1` 作为新的出卷目录。用第 1 节生成复核页，然后执行下列命令。压缩包必须使用新文件名。

```bash
python3 -B bundle.py dist/评审工具包.zip --smoke
python3 -B bundle.py dist/评审工具包.zip --check
```

`--smoke` 会把工具包解压到全新目录，重新验证题库、单元测试、试卷、记录和复核页。交给答题方时只发 `dist/v1/exam.zip`。
