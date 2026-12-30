# C 和 C++ 语言语义评测

这里的 1,600 个判断只涉及返回值依赖。查找 C 污点靶场、规则和 Checker ID，请看[164 个场景的说明](../yasa-c-extension/benchmark/README.md)。

**这套题检验一个具体问题。固定其他输入后，改变 `x` 会不会改变返回值？** 同一场景有两个相似的函数，一个会变，一个不会变。要求两题都判对，才能通过这一组。

[打开离线复核页](dist/复核.html) · [实测结果](RESULTS.md) · [800 组源码索引](evidence/catalog.csv) · [优先复核的 123 组](evidence/review-priority.csv) · [复现步骤](REPRODUCE.md) · [机器可读规则](rules.json)

## 评测范围

| 范围 | 评价项 | 成对场景 | 独立判定 | 典型考点 |
|---|---:|---:|---:|---|
| C11 | 100 | 400 | 800 | 指针别名、数组、结构体、宏、条件编译、不同文件之间的调用、非局部跳转、原子操作 |
| C++20 | 100 | 400 | 800 | 引用与复制、结构化绑定、重载、模板、约束、虚派发、异常、对象生命周期、协程 |
| 合计 | **200** | **800** | **1,600** | 每个评价项有四组，一共 800 道 T 和 800 道 F |

评分采用自建的有限输入域。材料沿用 xAST 的评价项层次、分级、场景、配对表达式和逐题说明。评审包有 `sast-c/engine` 和 `sast-cpp/engine` 两棵目录树，每个评价项都有 `config.json`。这里的 `engine` 是评审材料的目录名。

**本套题没有运行污点检查器，也没有接入蚂蚁官方计分插件。** 同一表达式里的两项可能抵消，例如 `x - x` 总为 0。按本规则它是 F。仅当输入改变分支时也可能得到 T。不要把分数写成污点检出率、调用图精确率或官方验收结果。

## 看懂一组题

取自 [结构化绑定](cases/cpp/accuracy/binding/decomposition.cpp) 的第一组。两个函数的前半段相同。

```cpp
std::pair<int, int> p{x, k};
auto [a, b] = p;    // a 和 b 绑定到一份副本
p.first = b;        // 修改原来的 p，副本中的 a 保持原值
```

| 最后一步 | k 固定为 0，x 从 0 到 3 | k 固定为 1，x 从 0 到 3 | 判定 |
|---|---|---|---|
| `return a + b;` | 0、1、2、3 | 1、2、3、4 | T |
| `return p.first + b;` | 0、0、0、0 | 2、2、2、2 | F |

只比较同一个 `k` 下的四次返回值。任意一行出现变化就判 T。第二题两行之间虽然不同，每行内部都恒定，所以判 F。[全部题目的八个返回值与判定证据](evidence/observations.csv) 可逐行复算。结论只适用于这八种输入。

C 的例子可以看 [对齐后的成员偏移](cases/c/completeness/layout/alignment.c) 或 [嵌套的 switch 标签](cases/c/accuracy/execution/switchlabels.c)。C++ 还可以看 [协程恢复](cases/cpp/completeness/state/awaiter.cpp)、[对象生命周期](cases/cpp/accuracy/lifetime/unionobject.cpp)、[多态调用](cases/cpp/accuracy/dispatch/virtuals.cpp) 和 [线程结束后的值](cases/cpp/accuracy/state/joined.cpp)。

## 配套规则和评分

| 材料 | 用途 |
|---|---|
| [rules.json](rules.json)、[expected.csv](expected.csv) | 固定输入域、T/F 判定、题号、分组和预期。版本与摘要在 [release.json](release.json) |
| [匿名试卷](dist/v1/exam.zip) | 仅发这一份给答题方。每题一个源文件，附依赖文件、说明和空白答卷 `predictions.csv` |
| [评审包](dist/v1/review.zip)、[题号映射密钥](dist/v1/key.json) | 评审方保管。评审包含答案、配置和场景解释，密钥必须与试卷对应 |
| [离线复核页](dist/复核.html) | 可按语言、级别、题集和转换诊断筛选，切换答案，查看源码、真实库样例并导出评审备注。可从“规则与校验”导入上次记录，冲突时保留已有备注。页面内含答案 |
| [已有配置清单](evidence/rules-inventory.json) | 记录 Engine 规则示例与靶场专用配置的路径、摘要和条目数。它们不参与返回值计分 |

**仓库中另有污点规则示例。** C、C++ 和 C Family 的三份示例各含 28 条 source、77 条 sink，除检查器编号外内容一致。[C 和 C++ 语义靶场](../../../engine/test/c-family/README.md)单独使用一对测试函数。早期 C 配置曾把两类规则放在一起，共 29 条 source 和 78 条 sink。条目数量不能说明 C++ 特性覆盖程度。

在本目录使用 Python 3.12 以上版本。离线复核和计分仅使用标准库。若通过源码检出打开此页，`dist` 需按[复现步骤](REPRODUCE.md)生成。下载完整评审工具包时请保留旁边的 `yasa-c-extension/benchmark/value-flow` 目录。

```bash
python3 -B assess.py check
python3 -B assess.py verify evidence
python3 -B assess.py score returned.csv --key dist/v1/key.json --markdown result.md
```

`returned.csv` 是答题方填写的两列 `id,prediction`。每行只能填 T 或 F。若事先约定单测 C++，在评分命令末尾加 `--language cpp`，仅交该语言的全部 800 行。缺号、重复、空白、未知编号、错误的密钥均应拒绝。分析失败不能直接当成 F。

主指标是**成对通过率**，分母为所选语言范围内的全部场景。同时按单题统计 TP、FP、FN、TN、精确率、召回率、F1、正确率和特异度。精确率看判成 T 的题里有多少真的为 T，召回率看所有 T 中找到了多少。没有预测正例时，精确率没有定义。成绩还会按语言、来源、评价项和题集拆开，并列出错题与源码位置。

## 材料如何维护

- [C11 v2](../yasa-c-extension/benchmark/value-flow/README.md) 原有 72 项直接复用，本轮在 [cases/c](cases/c) 新增 28 项，在 [cases/cpp](cases/cpp) 建立独立的 100 项。历史 C 成绩与本版存在重叠，不可相加。
- [基础集和复核集](evidence/catalog.csv) 按整个评价项切分，分别有 564 组和 236 组。两者均随评审材料公开。换匿名编号只能打乱顺序，无法产生新的盲测题。级别 1 至 3 由出题时指定，尚无外部难度校准。
- 所有题先写预期，再用不同编译器、优化级别和输入顺序运行，逐值核对。若新证据推翻预期，保留旧版、写明原因，发布新版本并对各方重算。不能按某个工具的输出修改预期。
- [20 个真实项目](RESULTS.md)用于核对构建、UAST 导出和库接口行为。主分只来自固定题库。新增项目和边界探针独立记录，避免重复计分。
