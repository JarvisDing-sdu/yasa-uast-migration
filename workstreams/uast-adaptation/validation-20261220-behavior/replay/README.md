# 如何复核实际行为验证

先看[实验记录](../论文实验记录.md)。用浏览器打开[逐行对照](../evidence/examples.html)，点击行号可定位到具体表达式。该页可单独离线打开，包含 303 组样例的源码与结果。需要自行统计时使用[逐例数据](../evidence/cases.csv)。以下命令从集成仓库根目录运行。

## 只读核对已有记录

需要 Python 3.12 或更高版本的标准库，保留断言。无需 Git、Node、Clang 或网络。脚本在内存中读取归档，不会执行包内程序。

```bash
B=workstreams/uast-adaptation/validation-20261220-behavior
(cd "$B" && sha256sum --check evidence/SHA256SUMS)
python3 -B "$B/replay/verify.py"
python3 -B "$B/replay/catalog.py" write-via-selected-c
python3 -B "$B/replay/catalog.py" pair-equal-10-cpp
```

`catalog.py` 将源码按行号展开。`cases.csv` 每行对应一组构建。`reference` 为执行参考，`before` 为对应基线，`native` 和 `cli` 分别是两种 Clang 提取结果。`headers` 组的 `before` 是第 9 版，`twins` 组没有旧版运行。顺序测试保留每次读取的行号和值，`null` 表示没能读出数值。`base_correct` 对整组判分，头文件组这列只反映标记，位置检查另见 `results.json → final → headers`。

[verify.py](verify.py) 重算逐例得分，核对编译记录、UAST、调用图与 SARIF，再与 [results.json](../evidence/results.json) 和 CSV 比较。另有 [27 项评分自检](test_verification.py) 与 [8 项联合检查](test_replay.py)。它们只改内存里的副本。普通复核不要使用维护选项 `--record`，这个选项会重写汇总和校验清单。

## 真正重跑小程序

需要已配置的 Engine、原生提取器、Node.js、tsx、Clang 和 GCC。实测环境为 Linux、Node 22.22.1、Clang 23.1.8、GCC 15.2.0、Python 3.14。工作区有 `runtime/llvm-23.1.8/bin` 时优先使用它。测试只编译和运行 [live.py](live.py) 及本目录生成器构造的小程序。

```bash
# 每组挑一个例子，默认只测自动提取
python3 -B "$B/replay/live.py" --engine engine

# 全部 303 组，额外重复命令行提取。输出文件必须尚不存在
OUT=$(mktemp -d)
BEHAVIOR_JOBS=3 python3 -B "$B/replay/live.py" --engine engine \
  --all --also-cli --out "$OUT/live.json"
```

每个程序分别用独立的临时目录，退出后回收临时文件。可以用 `BEHAVIOR_JOBS=1` 降低并发占用。每次测试先编译执行三次获得真实读数，再运行 YASA。`--also-cli` 在第二轮添加 `--nativeExtractor off`，两轮都走 Clang 后端。它用于检查两种提取方式的一致性，不需要给正常使用者新增参数。日常使用保留默认值即可。

| 想查看的环节 | 对应实现 |
| --- | --- |
| 来源标签的生成和按行核对 | [reference.py](reference.py) 生成两个真实地址和空指针。[compare.py](compare.py) 用同一输入分别选 A、B 进行观察。[anchors.py](anchors.py) 把报告中的节点标识关联回同次运行的树和调用边 |
| 跨翻译单元、条件编译 | [units.py](units.py) 与 [multifile.py](multifile.py)，每组 3 个编译单元和一个头文件，分别编译 `OFFSET=0`、`OFFSET=1` |
| 读取实际求值 | [numeric.py](numeric.py) 只对临时 Worker 增加一处导入。[observe.cjs](observe.cjs) 在普通求值返回后记录 `observe_integer` 的两个实参。[control.py](control.py) 对照未接入记录器的 Worker |
| 连续访问和逆序恢复 | [sequence_cases.py](sequence_cases.py) 与 [permutation_cases.py](permutation_cases.py) 写出预期轨迹。[timeline.py](timeline.py) 逐次比较。静态调用图允许出现运行时未走的分支 |
| 同一对象的两个字段 | [paired_cases.py](paired_cases.py) 生成测试输入，[paired.py](paired.py) 在相邻两行读标记与整数，[check_pairs.py](check_pairs.py) 要求二者同时吻合 |
| 文件和行号 | [align.py](align.py) 把原始源码、预处理文本、Clang AST 和 UAST 对齐。[headers.py](headers.py) 检验构造写入的来源和实际顺序 |

所有主测试均用统一入口 `--language c-cpp`。来源组在 `--dumpAST` 后使用 `--dumpAllCG`、构建配置和两份观察规则。整数与顺序组在运行中直接读取导出的 UAST，观察规则为空。报告里的标记表示哪个测试值到达指定位置。整数记录器只读取已有的实参值，不计算或写回预期。414 对观察实验包括整数 106 对、访问顺序 68 对、交换序列 96 对和同一对象联合读数 144 对，已计入两种提取方式。

## 版本与归档

实验先在本地快照上完成，随后将第 0 版和第 10 版分别提交为 [0abed8d](https://github.com/JarvisDing-sdu/yasa-engine/commit/0abed8dec3dfed323547a0f722b61fe162af0ead) 和 [906c7a8](https://github.com/JarvisDing-sdu/yasa-engine/commit/906c7a83d9d86c63c96412b69767f89b6cb47a0d)。这两个提交都从同一基线 [db43192](https://github.com/JarvisDing-sdu/yasa-engine/commit/db431928106a2ebbabbd9271ba003f5dc1e12efc) 计算完整差异。要核实归档补丁与已发布代码对应，只需拥有三个 Git 对象和 GNU sha256sum，无需编译 Engine 或切换工作目录。

```bash
for rev in 0abed8dec3dfed323547a0f722b61fe162af0ead 906c7a83d9d86c63c96412b69767f89b6cb47a0d; do
  git -C engine diff --no-ext-diff --no-textconv --no-color --abbrev=7 --binary \
    --src-prefix=a/ --dst-prefix=b/ db431928106a2ebbabbd9271ba003f5dc1e12efc "$rev" | sha256sum
done
```

依次与 [results.json](../evidence/results.json) 的 `engine.versions["0"].patch` 和 `engine.versions["10"].patch` 对照，摘要开头分别为 `1473aa3c4e9b`、`5fe6ce9a6166`。补丁按本次 Git 默认差异格式生成，若本地格式不同，仍可按下方步骤核对源码。第 9 版只作定位修复前的对照，保存在归档的 `be9.patch`。

**可选源码复核** 需要本地 Engine 的 Git 基线对象和已构建的原生提取器。确认归档来源可信后执行。

```bash
python3 -B "$B/replay/verify.py" --check-engine engine
```

[versions.py](versions.py) 在临时目录重建 11 份源码快照，检查 363 个 `src` 下的 TypeScript 文件、改动范围、补丁和当前提取器摘要。不会把补丁应用到工作区。版本编号是实验过程中的本地快照。对应的 Git 基线为集成仓库 `d82858d2`、Engine `db431928`、UAST `6f10528f`。完整哈希、改动文件和逐轮摘要在 `results.json → engine`。

| [证据目录](../evidence/)中的文件 | 保存的内容 |
| --- | --- |
| `behavior.tar.xz` | 输入计划、程序源码、原生执行输出、起始版和中间版本的 33 组运行。`baseline.patch` 与[上一轮归档](../../validation-20261220/evidence/records.zip)中的 `patches/final23.patch` 相同 |
| `final.tar.xz` | 最终运行、头文件组、既有样例的 276 次观察、测试日志和 `v10/`。其中 `be10.patch` 对应 Engine Git 基线，`changes.patch` 对应本轮开始前的本地代码。二者选其一，不叠加 |
| `visits`、`permutations`、`controls` 及各自 `-final` 归档 | 顺序访问、四位置交换、未插入记录器的对照。文件名带 `-final` 的对应第 10 版 |
| `paired.tar.xz`、`rerun.tar.xz` | 第 10 版后追加的 36 组联合观察，以及真实工作区另起临时目录的快速与全量复跑记录 |
| `projects.tar.xz`、`export-final.tar.xz` | 九个项目的范围、导出清单、逐项摘要、复核记录、诊断分类和来源坐标。仅保存项目元数据与核对证据，未打包完整项目或大型 UAST |

每份归档内的 `contents.json` 是逐文件的 SHA-256 清单。发布时把项目日志和 Leptonica 三次单文件复跑记录中指向本地仓库的绝对路径替换为 `$ROOT`，保留编译参数和读数。输出目录中包含运行时临时路径，复核不要求这些路径仍存在。主实验的校验和只用于检测内容变化，不能单独证明实验发生时间。

## 九项目和异常记录

项目复跑需重新取得原项目和各自的编译数据库，参考[上一轮复核步骤](../../validation-20261220/replay/README.md)、[批量导出](../../validation-20261220/replay/round.sh)、[逐项导出](../../validation-20261220/replay/large.py)。[sourcecheck.py](sourcecheck.py) 在运行时对带构造初始化节点的单元另跑 `clang++ -E`，按展开行反查原文件和行号，核对对应物理行非空。离线复核只检查这些记录与摘要的一致性。重新采集项目输入需要 Python 3.14 的 `compression.zstd`。

- OpenEXR 第 9、10 版均有一次输出写入失败，各完成 134/135，错误码 `-122`。压缩临时产物后单独重跑，完成 135/135。`strict` 返回 3 表示有转换缺口。第 9 版 Leptonica 的一次逐文件子进程退出 2，未给错误信息，同一文件单独复跑三次均成功，未确定原因。
- 第 10 版多文件命令行组第一次保存总表时报配额错误。已有 16 条结果与重跑一致。快速复跑脚本首次启动时缺少对照目录，修正目录创建顺序后重新执行。
- 受限环境中 Parser 首轮出现 5 个失败后中断。单独的流式子进程测试在受限环境中失败、在外部通过。相同源码在外部完整运行 Parser 的 432 项测试通过。另有 84 项选定的 C/C++ Analyzer 测试、128 项分支与参数相关回归通过。这些结果没有覆盖 Engine 的全部测试。
