# C++ 语义评测的复核方法

## 离线复算

在集成仓库根目录运行，Python 3.9 及以上版本即可，无需初始化子模块。

```sh
cd workstreams/c-family/yasa-cpp-extension/results/cpp-oop-20270101
python3 -B verify.py
```

[复核脚本](verify.py) 先检查 [文件摘要](SHA256SUMS)，再从保存的记录重算指定边命中、正反例分数、Juliet 分层计数及 JsonCpp 重点位置，检查与[主报告](README.md)对应的结果。页面可用浏览器离线打开，切换分析模式只改变调用图列。

这里保存了逐例输入和测量记录。完整的 UAST、原始图、SARIF、第三方库、编译器及中间目录未随本提交上传。复算可检查公开记录间的一致性，重新采集则需要固定版本的引擎和工具链。

## 70 组受控程序

- [程序与观测位置](evidence/programs.json) 每条包含静态输入 `source`、带调用记录的 `instrumented`、调用行 `calls`、定义行 `defs` 和观察行 `obs`。对同一个标签，按调用行和定义行的组合核对目标。阶段内多次执行只计一条边。
- [原生执行与静态告警](evidence/observations.json) 记录每份程序四次运行的输出与调用标签，以及静态报告中各观察位置的路径行号。每对程序按编号相同、后缀 T 和 F 配对。两个输入中有一次在最终位置观察到标记即为正例。仅对指定输入和位置作判断。
- [逐例结果](evidence/cases.csv)、[逐边记录](evidence/edges.csv)、[分组统计](evidence/groups.csv) 分别按程序、指定边和特性整理。`graph` 为独立建图，`combined` 为联合分析。`actual` 是该调用行在本文件中连到的定义行。`unknown` 记录无定义位置的候选。一个表达式可能还包含其他调用。
- [去探针检查](evidence/isolation.csv) 比较移除两个直接观察点前后最终位置的结论。[额外输入与输出](evidence/mechanism-inputs.json) 对应[机制对照](evidence/mechanism.csv)的 50 份程序，和主表分开。
- [已有题库的返回值复测](evidence/xast-reference.csv) 对应 [xast-values 观测表](../../../xast-values/evidence/observations.csv)，按固定 k 后改变 x 的结果比较，未计入污点分数。

### 复跑一个样例

在本目录运行下面的示例。以 V03T 为例，给 `TEST_CHOICE` 分别传 0、1，检查两个动态候选。将编号换成 V03F 可以检查负例。这里用 [runtime.cpp](evidence/runtime.cpp) 提供无害标记的运行时定义。静态分析只选择原始的 unit.cpp，使用[标记与观察点规则](evidence/rules.json)。

```sh
set -eu
OUT="$(mktemp -d)"
export OUT
python3 -B - <<'PY'
from pathlib import Path
import json, os
out = Path(os.environ["OUT"])
rows = json.loads(Path("evidence/programs.json").read_bytes())
item = next(r for r in rows if r["key"] == "V03T")
for field, name in (("source", "unit.cpp"), ("instrumented", "instrumented.cpp")):
    (out / name).write_bytes(item[field].encode())
PY
clang++ -std=c++17 -O0 "$OUT/instrumented.cpp" evidence/runtime.cpp -o "$OUT/traced"
clang++ -std=c++17 -O2 "$OUT/unit.cpp" evidence/runtime.cpp -o "$OUT/plain"
for bit in 0 1; do
  TEST_CHOICE="$bit" "$OUT/traced"
  TEST_CHOICE="$bit" "$OUT/plain"
done
```

静态扫描使用每个程序独立的编译数据库和链接域。编译命令为 `clang++ -std=c++17 -c unit.cpp`，编译器及输入均用绝对路径。用与原生提取器配套的 Clang，编译并行度为 1。按 [Engine 构建配置约定](https://github.com/JarvisDing-sdu/yasa-engine/blob/eceaf8f5253025efe365b8ae513134b5996657bb/docs/c-family.md#inputs) 生成编译条目 ID 和 profile。在 Engine 根目录下对相同的数据库和 profile 执行两次。每次使用新的报告目录。

```sh
node --import tsx src/main.ts --language c-cpp --astBackend clang \
  --nativeExtractor required --workerCount 1 --sourcePath "$SOURCE" \
  --compileCommands "$DB" --buildProfile "$PROFILE" --ruleConfigFile "$RULES" \
  --dumpAllCG --callgraphOnly --report "$GRAPH_REPORT"
node --import tsx src/main.ts --language c-cpp --astBackend clang \
  --nativeExtractor required --workerCount 1 --sourcePath "$SOURCE" \
  --compileCommands "$DB" --buildProfile "$PROFILE" --ruleConfigFile "$RULES" \
  --dumpAllCG --report "$COMBINED_REPORT"
```

## JsonCpp 与 Juliet

JsonCpp 使用[正例](evidence/json-positive.cpp)和[反例](evidence/json-negative.cpp)，各与 jsoncpp_static 目标的三个编译单元组成一个域。运行时输入见[八次核验](evidence/json-checks.json)。扫描保留 CMake 生成的 C++11 参数，两种模式各用 2 个编译 worker。核对[调用与定义行](evidence/json-sites.csv)、[前端字段](evidence/json-front.json)及[入口和失败状态](evidence/json-evaluation.json)。纯字符串流对照另用 C++17，见[输入 T](evidence/stream-test.cpp)、[输入 F](evidence/stream-control.cpp)、[结果 T](evidence/stream-T.json) 和 [结果 F](evidence/stream-F.json)。

Juliet 使用[历史评分清单](../m1-review-fixes/juliet/)中后缀为 81 至 84 的组，按原文件名收齐同组实现和头文件，编译参数包含 `-std=c++17 -DINCLUDEMAIN` 和 testcasesupport 的包含路径。每组独立建域，使用统一 Clang 入口、默认污点规则和 2 个编译 worker。只做静态扫描。Windows 交叉目标使用 `--target=x86_64-w64-windows-gnu`，指定 LLVM-MinGW 的 sysroot 和 C++、C 系统头目录。未替换不兼容的案例。

[逐组表](evidence/juliet.csv)中 `juliet` 表示 macOS，`windows` 表示交叉目标。先核对单元、入口与工作进程状态，再按主要告警的原文件和行号归类。任一 good 分支命中即记该组误报。只对 complete 计算正式混淆矩阵。partial 保留产物和局部命中，unavailable 保留失败状态及已有输出。见[分层汇总](evidence/juliet-groups.csv)与[全部告警位置和报告路径](evidence/juliet-traces.csv)。
