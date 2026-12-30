# C11 语义基准评审记录

**结论　可提交内部试评，尚无企业验收结论。** 截至 2026-12-16，本版验证了给定输入域内的返回值依赖，也进行了 YASA 的 UAST 结构复测。没有用编译器核验结果替代 YASA 的预测。未取得企业指定的 C 评分合同、阈值或评审签字。

## 1　交付范围

| 主题 | 场景 | 典型源码 |
|---|---:|---|
| 指针、对象与存储 | 72 | [二级指针](cases/accuracy/pointer/indirectAlias.c)、[结构体复制](cases/accuracy/fields/copy.c)、[柔性数组与分配](cases/completeness/objects/allocation.c) |
| 执行顺序和路径 | 36 | [循环携带依赖](cases/accuracy/flow/loop.c)、[后向跳转](cases/accuracy/path/jump.c)、[非局部跳转](cases/accuracy/path/nonlocal.c) |
| 函数、模块与库 | 84 | [变参](cases/completeness/functions/variadic.c)、[三文件同名函数](cases/completeness/linkage/bridge.c)、[不透明结构体](cases/completeness/linkage/opaque.c) |
| 类型、表达式与宏 | 68 | [泛型选择](cases/completeness/types/selection.c)、[条件编译](cases/completeness/preprocessor/selection.c)、[同一 .def 多次展开](cases/completeness/preprocessor/definitionList.c) |
| 组合计算 | 28 | [环形队列](cases/accuracy/kernels/queue.c)、[直方图](cases/completeness/kernels/histogram.c)、[游程编码](cases/completeness/kernels/packing.c) |

288 个场景包含 288 个正例、288 个反例。正例分别在 a 和 b 两侧各 144 次。常规组 228 组，复核组 60 组，按整个评价项分组，两个集合没有共用同一评价项。复核组同样由本项目编写，不能代替独立第三方保留集。组合计算为自建小程序，不能外推到真实大型项目。

## 2　与 xAST 的对应关系

按[开发规范](https://github.com/alipay/ant-application-security-testing-benchmark/wiki/xAST评价体系开发规范)设计评价项树、单题文件、T/F 文件名、注释和配对表达式。评审包在 `sast-c/engine/` 下使用三级路径。每个评价项的 `config.json` 参照现有语言的 `evaluation_item → scene_levels → scene_list` 结构，每条 `compose` 要求正例为真且反例为假。C 实现只认这一种配对形式，不解释任意表达式。

下表按配置中的场景条目计数。它说明题库组织规模，不能用来比较工具效果。两份官方仓库快照均固定到提交，主分支共核对 306 个配置文件。

| 语言 | [本地分支快照](https://github.com/alipay/ant-application-security-testing-benchmark/tree/32a74f8dec9dcacfd99a9053ebd8b545a34e09c7)场景 | [主分支快照](https://github.com/alipay/ant-application-security-testing-benchmark/tree/d825758202b89066f48f4ff87d4d3539b944f513)评价项 | 准确度类场景 | 完整度类场景 | 主分支场景合计 |
|---|---:|---:|---:|---:|---:|
| Java | 169 | 54 | 77 | 144 | 221 |
| Go | 173 | 55 | 71 | 170 | 241 |
| JavaScript | 183 | 55 | 64 | 202 | 266 |
| PHP | — | 26 | 32 | 99 | 131 |
| Python 2 | 268 | 52 | 61 | 199 | 260 |
| Python 3 | 326 | 61 | 76 | 251 | 327 |
| **本地 C11 候选版** | — | **72** | **120** | **168** | **288** |

[主分支统计](evidence/xast-main.json)按严格 JSON 读取，Python 2 一份配置含尾逗号而未计入，Go 有一份空配置。Java 跨模块目录未发现同结构的配置，未按文件数补算。[本地分支统计](evidence/xast-local.json)来自 `main-forYasaTest`。可用 `python3 compare_reference.py` 重算本地版，或用 `--snapshot main --repo <包含该提交的本地仓库>` 重算主分支版。

本版 L1 为直接语句或表达式（30 组），L2 为需要结合多步状态或类型的场景（148 组），L3 为多对象、跨单元或组合推理场景（110 组）。这是本地难度标记，没有折算成 xAST 官方成熟度。C 分值来自配套 Python 评分器，未接入上游 Java 评分器。

## 3　验收证据

- **标签核验**　Clang 21.1.8、GCC 15.2.0 各使用 `-O0`、`-O2`，四组均符合 576 项预期。每组核对 4,608 个输入输出记录，正序、逆序及轮换调用结果一致。[运行记录](evidence/verification.json) · [逐题返回值](evidence/observations.csv)
- **评分自检**　全部报 T 的召回率是 100%，成对通过率为 0/288。仅测 `k=0` 会漏掉 16 项，混合两种 k 判断会误判 237 项。这些是刻意设置的错误对照。30 项自动化测试通过，两种交付包分别解压、编译、重跑并核对返回值。
- **结构核验**　通过 YASA 统一 `--language c-cpp --dumpAllAST --astBackend clang` 检查根节点、函数名、参数名、返回语句、源文件和起始行。两种宏配置下 `config_a` 与 `config_b` 返回的变量互换。该检查不能证明每个表达式都完整转换。

| 输入和前端 | 导出单元 | 语法诊断 | 有转换缺口的单元 | 转换诊断条数 |
|---|---:|---:|---:|---:|
| [成组，Clang 21 CLI](evidence/uast-cli.json) | 75/75 | 0 | 2 | 12 |
| [成组，Clang 23 原生](evidence/uast-native.json) | 75/75 | 0 | 2 | 12 |
| [匿名拆题，Clang 23 原生](evidence/uast-exam.json) | 578/578 | 0 | 10 | 12 |

成组源码共有 72 个评价项文件和 2 个辅助 C 文件，其中一份文件按两种配置处理。574 个不同题目函数中，只有一对按配置分别计分，所以有 576 个判定项。重复编译的文件还有两对不随配置改变的函数，共检查了 580 个题目函数定义实例。拆题后为 576 个题目文件加 2 个辅助文件。

缺口集中在[单线程原子操作](cases/completeness/objects/atomic.c)的 8 项共 10 条 `atomic_memory_semantics` 和[复数](cases/completeness/types/floating.c)的 2 项共 2 条 `ImaginaryLiteral`。全部保留，未将其自动判成错误或正确。若对方要求零转换诊断，当前这项不能通过。原子题只评单线程中的值，未验证跨线程顺序。

## 4　复现与外部验收

运行[使用说明](README.md)中的核验、导出命令后，如具备本机的 Engine 源码依赖、Clang 23 与已编译原生提取器，可在本目录执行以下命令。`--strict` 会在存在转换诊断时返回非零退出码。两份子仓库实测时都有本地改动，记录中的提交号无法单独重现整个工作区。基准评分不依赖这两个仓库。

```bash
python3 -B check_uast.py --cc clang --native off --report "$run/cli.json"
cc23=../../../../../runtime/llvm-23.1.8/bin/clang
python3 -B check_uast.py --cc "$cc23" --native required --report "$run/native.json"
python3 -B check_uast.py --cc "$cc23" --native required \
  --exam "$run/package/exam" --report "$run/exam.json"
```

正式评测前需与对方约定判定对象、输入范围、未完成项处理和分数阈值。版本冻结后，由另一名评审复查样例与标签，受测方仅接收匿名题，返回真实预测及版本记录。现有证据支持 C 语义基准试评，尚未给出 YASA 污点检查的准召率。若拟贡献给 xAST，按[贡献说明](https://github.com/alipay/ant-application-security-testing-benchmark/blob/main/CONTRIBUTING.md)先沟通评价项，再提交样例等待维护者审阅。
