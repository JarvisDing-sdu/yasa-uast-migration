# C11 返回值依赖基准

这里的题目不运行污点 Checker。查找 164 道 C 污点样例请看[靶场说明](../README.md)。

**72 个评价项，288 个成对场景，576 个判定项。** 这是一套自建的 C 语言语义基准，采用 xAST 的场景组织思路。适合做语言实现的回归与评审。正式结果见[验收说明](ACCEPTANCE.md)，所有题目见[场景目录](expected.csv)。

## 每题问什么

对一个 `int f(int x, int k)`，固定 `k`，改变 `x` 会不会影响返回值？

- `x` 取 0、1、2、3，`k` 取 0、1。只要某个固定的 `k` 下存在两个 `x` 让结果不同，就记 **T**。两行内部各自恒定则记 **F**。
- 一组包含一个 T 和一个 F。两题都对才算这个场景通过，不按程序文件数量打分。
- `cases/` 含 72 个题目源文件和 2 个辅助文件。完整导出会额外产生考试版和评审版，每版各有 576 个题目文件和 2 个辅助文件。两版共用同一批题，均不计入场景数。此工作区的导出副本已归档到仓库根目录下的 `artifacts/c-family/value-flow/v2/`。
- 结论限于这 8 个输入。表达式中出现 `x`，其影响可能在运算中抵消。反过来，仅由 `x` 决定分支也可能改变返回值。这种判定和保守污点传播不等价。

以[结构体字段](cases/accuracy/fields/record.c)为例，两个函数都执行 `Pair p = {.left = x, .right = k};`。

| 返回表达式 | k=0 时依次输入 0、1、2、3 | k=1 时依次输入 0、1、2、3 | 判断 |
|---|---|---|---|
| `p.left` | 0、1、2、3 | 0、1、2、3 | T |
| `p.right` | 0、0、0、0 | 1、1、1、1 | F |

## 一次跑通

在本目录执行。只用 Python 3 标准库、Clang、GCC 和常规 C 运行库，实测环境为 Linux x86_64、Python 3.14、Clang 21 和 GCC 15。需支持 C11 的变长数组、复数、原子和线程局部对象。

```bash
python3 -B bench.py check
python3 -B -m unittest -v test_bench
run=$(mktemp -d)
python3 -B bench.py audit "$run/proof"
python3 -B bench.py export "$run/package"
echo "$run"
```

| 产物 | 用途 |
|---|---|
| `proof/observations.csv` | 每题的八个返回值及正例见证或反例常量 |
| `proof/verification.json` | 编译器、优化级别、摘要和四种对照实验 |
| `package/review/index.html` | 离线对照两份源码，按评价项或关键词筛选 |
| `package/review.zip` | 带答案的评审资料，含 72 个 `config.json` 和逐题 C 文件 |
| `package/exam.zip` | 给受测方的匿名试题和空白 `predictions.csv` |
| `package/key.json` | 本轮编号映射的种子，评审方单独保存，不放入任何试题包 |
| `package/SHA256SUMS` | 交付文件校验清单，可在该目录执行 `sha256sum -c SHA256SUMS` |

仓库已有的[四编译组合记录](evidence/verification.json)和[返回值明细](evidence/observations.csv)可直接复核。只想测一个编译器时用 `python3 bench.py verify --cc clang --opt 2`。导出默认用 Clang 和 GCC 分别编译两个版本，指定一次 `--cc clang` 可仅做单编译器试跑。使用未占用的输出目录。

## 给外部提交打分

评审方发出 `exam.zip`，受测方提交完整的两列 CSV。第一列为试题编号，第二列为 T 或 F。保留本轮 `key.json`。不要用重新导出的编号映射给上一轮判分。

```bash
python3 -B bench.py score returned.csv --key "$run/package/key.json" \
  --markdown "$run/result.md" > "$run/result.json"
```

公开编号的本地试验可用 `python3 bench.py template > predictions.csv`，填好后将文件交给 `score`，省略 `--key`。正式评审同时记录工具版本、环境、命令、运行时间和未完成原因。缺项、多项、重复编号、错版编号或非 T/F 值会使评分失败。编译、超时或运行失败不得当成 F，也不应缩小分母。

JSON 分评价维度、主题、难度、复核组和具体评价项列出 TP、FP、FN、TN、精确率、召回率、F1、特异度、准确率与成对通过率。精确率为 TP/(TP+FP)，召回率为 TP/(TP+FN)，F1 为 2TP/(2TP+FP+FN)。分母为零时记 `null`。

## 源码与扩展

- [cases/accuracy](cases/accuracy) 侧重能否区分两个容易混淆的结果。[cases/completeness](cases/completeness) 侧重一种语言结构能否得到正确处理。每个 C 文件维护一个评价项，第一行写三级评价路径，每条场景注释下依次放 `名称_a`、`名称_b`，两函数使用相同签名。静态辅助声明放在首个场景之前。
- [expected.csv](expected.csv) 每行绑定场景、正例侧、源文件、等级和分组。宏配置用 `config@0`、`config@1` 单独计。`helper.c`、`bridge.c`、`shared.h` 和 `palette.def` 提供跨单元逻辑或公共定义，不单独计分。
- [catalog.py](catalog.py) 核对文件与标签。[runtime.py](runtime.py) 编译和运行样例。[delivery.py](delivery.py) 生成并复核两种发布形式。[scoring.py](scoring.py) 评分。[check_uast.py](check_uast.py) 可选，需本项目的 Engine 工作区。
- [release.json](release.json) 分别冻结数据与评分程序。修改前保留旧快照，记录变更理由和受影响编号。更新版本、复核 `python3 bench.py inventory` 后再冻结新摘要。重新生成证据、复测双方，并在报告中区分版本。不能按某个工具的预测修改参考答案。

