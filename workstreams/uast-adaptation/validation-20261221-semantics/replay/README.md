# 怎样复核语义测试

[读结果](../README.md) · [按程序查读数](../readings.html) · [下载逐行结果](../readings.csv)

## 先核对已有记录

在迁移仓库根目录运行。保留相邻的 `validation-20261220-behavior`、`validation-20261220-references`、`validation-20261221` 和 `validation-20261221-branches` 目录，脚本会复用其中的读取器与历史参考值。使用 Python 3.12 以上，开启断言。

```bash
R="$PWD/workstreams/uast-adaptation/validation-20261221-semantics"
(cd "$R" && sha256sum --quiet -c SHA256SUMS)
python3 -B "$R/replay/test_score.py"
python3 -B "$R/replay/score.py"
python3 -B "$R/replay/check_inputs.py"
python3 -B "$R/replay/show.py"
```

上述步骤不运行样例或 YASA。它们校验文件、测试计分规则、从原始记录重算分数、分别复核固定输入，并核对静态页面。评分与页面脚本默认只读，带 `--write` 才会重建汇总或页面。9 项评分自测包含打乱读数后同步修改汇总、少一组编译器结果、重复行、未知值和多余候选等反例。最后一项在内存中对调 `argc=2` 和 `argc=3` 对应的第 11 行读数。原集合不变，逐输入检查必须准确指出这两个错误。归档内容始终不变。

| 记录 | 能复核什么 |
| --- | --- |
| [paired.tar.xz](../evidence/paired.tar.xz) | 首批 145 个程序的输入、参考运行、观测与对照记录、五个代表程序的原生 AST 及部分中间版本 |
| [combinations.tar.xz](../evidence/combinations.tar.xz) | 后续 32、22、24 个程序，保留初次失败、同名字段及析构顺序的证据。最后 24 个程序只有最终版本 |
| [fixed-inputs.tar.xz](../evidence/fixed-inputs.tar.xz) | 48 个原程序派生的 190 个固定输入变体。逐一比对三个构建下的原程序与变体输出、原生及命令行两种提取方式的静态取值，另见[明细](../input-checks.csv) |
| [regression.tar.xz](../evidence/regression.tar.xz) | 258 个旧程序复测时的观测记录，参考值取自前两轮归档 |
| [projects.tar.xz](../evidence/projects.tar.xz) | 两个项目的构建输入记录、147 个单元的指纹及结构检查结果，每个项目保留一份代表树。没有保存两个仓库的全部源码与树 |
| [tests.json](../evidence/tests.json) | Engine 基准提交、各阶段摘要、16 份测试文件、两组 Mocha 命令和类型检查结果 |

## 核对版本

```bash
python3 -B "$R/replay/verify_patches.py" --engine engine
python3 -B "$R/replay/score.py" --engine engine
```

第一条从 Engine 提交 `4741f7861e447722b99a188d450dcc8902b0e078` 分别还原[上轮版本](../../validation-20261221-branches/evidence/changes.patch)、[首次定版](../evidence/checkpoint.patch)和[最终版](../evidence/changes.patch)。三个补丁都以同一提交为起点，不能叠加。脚本只在临时目录中应用补丁，用每版 367 份源码和记录的原生提取器摘要核对版本，并检查最终版的测试文件。第二条还会核对当前工作区的源码、实际二进制和测试文件。重新构建的二进制可能有不同摘要，须单列为另一次运行。

## 从源码复跑

实测环境为 Linux、Python 3.14.4、Node.js 22.22.1、Clang 23.1.8、GCC 15.2、GLib 2.88.0。需要 Engine 的依赖、原生提取器、`pkg-config` 和 GLib 开发包。先跑不依赖 Recast 的整数缩窄组，预期 C 和 C++ 共 10 个程序，两个提取方式各核对 46 处。

```bash
export PATH="$PWD/runtime/llvm-23.1.8/bin:$PATH"
out=$(mktemp -d /tmp/yasa-semantics.XXXXXXXX)
export TMPDIR="$out"
python3 -B "$R/replay/protocol.py" "$out/small" --group widths --jobs 2 --engine engine
```

每个小程序先固定代码、输入和预期值，再由 Clang 和 GCC 编译运行。三组实测均吻合才继续。[驱动](../../validation-20261221-branches/replay/run.py)按[统一命令](../../validation-20261220-references/opensubdiv/measure.py)运行 `--language c-cpp --astBackend clang --dumpAllCG`。默认自动提取须实际使用原生提取器。另加 `--nativeExtractor off` 复核 Clang 命令行提取。两次使用同一配置，结果只计一次。

观测器装在 Engine 临时副本中，只读取 `observe_integer` 的实参与行号。使用空的来源与汇聚口配置，保持 Analyzer 执行。新程序还用原 Worker 做对照，核对归一化的清单、UAST、调用图和 SARIF。查看 `$out/small/final-widths/auto.json` 和 `off.json` 可以定位不同的行。

完整复跑时，先把 `RECAST` 设为 Recast Navigation 1.6.0 的源码根目录。首批的 GLib 和 Recast 头文件需要与[原始摘要](../../validation-20261221-branches/replay/conditions.py)相同。`--before` 可另指定上轮 Engine 的路径。新结果写到全新目录，避免覆盖原始证据。

```bash
python3 -B "$R/replay/protocol.py" "$out/primary" --recast "$RECAST" --jobs 2 --engine engine
python3 -B "$R/replay/post.py" --run "$out/extra" --jobs 2 --engine engine
python3 -B "$R/replay/check_inputs.py" --run "$out/fixed" --jobs 2 --engine engine
```

第三条只把多输入样例中未使用的 `argv` 和入口参数 `argc` 换成局部整数，按原输入编号逐个赋初值。复核时严格比对源码，除这两行外必须相同。`check_inputs.py` 离线复核还要求运行结果能按位置重新组成原来的集合。变体属于同一批样例的补充检查。

## 复跑项目结构检查

两份编译数据库均由 CMake、Ninja、Clang 和 Release 配置产生，启用 `CMAKE_EXPORT_COMPILE_COMMANDS`。Recast 关闭 DEMO、EXAMPLES 和 TESTS。libwebp 1.5.0 启用 SIMD，关闭 VWEBP、EXTRAS 和 FUZZTEST。把 `WEBP` 设为源码根目录，`RECAST_DB` 和 `WEBP_DB` 分别指向两份 `compile_commands.json`。

```bash
python3 -B "$R/replay/projects.py" recast "$out/recast" "$RECAST" "$RECAST_DB" --engine engine
python3 -B "$R/replay/projects.py" webp "$out/webp" "$WEBP" "$WEBP_DB" --engine engine
```

脚本分别要求 30 和 117 个单元。若依赖、构建选项或文件集合变了，先核对构建数据库。项目组只比较批量与单独导出的树、声明关联及指定结构，不能并入运行读数的分母。
