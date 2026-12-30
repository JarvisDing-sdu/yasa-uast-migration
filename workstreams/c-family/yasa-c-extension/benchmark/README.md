# C 污点靶场（sast-c）

**共 250 道 C 题，129 道应报告，121 道不应报告。** 这套自建题库沿用 xAST 的组织方式。数字来自题目标注，不代表 YASA 已经答对了多少题。

[C 题目](sast-c/case) · [C 分类与配对](../../../../engine/test/c-family/benchmarks/sast-c/catalog.json) · [C++ 题目](../../../../engine/test/c-family/benchmarks/sast-cpp/case/) · [统一测试说明](../../../../engine/test/c-family/README.md)

**看题目时按语义分类，复现旧记录时按原路径查找。** 这里保留原始 C 题目、文件名和目录。分类表将 230 道语义题分成 11 类，另外 20 道 API 题单独计分。C++ 语义题有独立的[配对表](../../../../engine/test/c-family/benchmarks/sast-cpp/catalog.json)，不计入这 250 题。

## 哪些算一道题

只数 `sast-c/case/`。文件名以 `_T.c` 或 `_F.c` 结尾时算一道题。目录名以 `_T` 或 `_F` 结尾时，整个目录算一道，里面的文件不再单独计题。234 道按文件计，16 道按目录计，共有 260 个 C 源文件。

| 题目目录 | 主要内容 | T | F | 场景 |
| --- | --- | ---: | ---: | ---: |
| [completeness](sast-c/case/completeness) | 赋值、指针、宏、跨文件传递 | 31 | 31 | 62 |
| [accuracy](sast-c/case/accuracy) | 字段、调用上下文、控制流 | 31 | 31 | 62 |
| [real_api](sast-c/case/real_api) | 首批 API 样例 | 7 | 2 | 9 |
| [c_semantics](sast-c/case/c_semantics) | [原始 82 题元数据](c_semantics_cases.json)及新增 35 道对照题 | 60 | 57 | 117 |
| **总计** | **原有 164 题和新增 86 题** | **129** | **121** | **250** |

## 正负例怎么配对

例如[直接赋值 T](sast-c/case/completeness/expression/assign_direct_001_T.c)与[覆盖赋值 F](sast-c/case/completeness/expression/overwrite_008_F.c)都测试赋值。前者保留原值，后者在读取前用常量覆盖。只有正例命中、反例未命中，这一组才算通过。

原来有 29 组对照和 86 道单题。补齐后，**两两配对的 230 道 C 语义题形成 115 组**。新增题放在原题旁边，保留相同的编译参数。每组的分类、题号和关键差异记在分类表里。新题成组加入，按[标签复核说明](../../../../engine/test/c-family/README.md#独立复核标签)用 Clang 运行样例。

## 运行与评分

在父仓库根目录运行以下命令。

```bash
npm --prefix engine run test-c-cpp
```

[测试脚本](../../../../engine/test/c-family/run-benchmark.ts)统一走 `--language c-cpp --astBackend clang`。Clang 按各文件的编译配置解析源码，转换为 UAST 后交给 `CFamilyAnalyzer`。同一道题的多个源文件一起分析，各题相互隔离。[构建配置](../../../../engine/test/c-family/config/benchmark-build.json)为指定样例提供宏，每次只测选中分支。

打开 `engine/test/c-family/report/c-cpp-<时间戳>/summary.md` 查看三组成绩和正反例明细。各分组的 `summary.json` 保留逐题记录。[评分脚本](../../../../engine/test/c-family/benchmarks/score.ts)按场景计分，同一题的重复报告只算一次。转换未完成的题和所在组标为 `incomplete`，不会因没有报告而算成反例通过。

## 这批题用哪套规则

三个分组都用 `taint-flow-c-family-default` 和检查器 `taint_flow_c_cpp_input`，分别加载以下规则。

- 230 道 C 语义题和 48 道 C++ 语义题共用[专用测试规则](../../../../engine/test/c-family/config/rule_config_xast_c.json)。起点是 `taint_src()` 的返回值，终点是 `taint_sink()` 的第一个参数。只统计该终点的报告。
- 20 道 C API 题采用 [C Family 默认规则](../../../../engine/resource/example-rule-config/rule_config_c_family.json)，其中 `real_api/` 有 9 道，`c_semantics/real/` 有 11 道。按题内是否有报告计分。

Engine 本地的 `test/c-family/benchmarks/sast-c/case` 链接到这里的 C 源码。这里的 `rule_config_xast_c.json` 链接到 Engine 的测试规则。

## 历史复现

旧版保存在父仓库提交 `231f64966c23a09ee4e684d616925771d99b130a`。该版本固定了 Engine `508b006` 和 UAST `7c70b42`。如需复现，请在单独的检出目录使用该提交和它记录的子模块版本，按当时的 `yasa-cpp-extension/scripts/c_regression.py` 和配套规则运行。历史结果保留在原处，日常命令不读取旧基线。

## 容易重复统计的材料

| 材料 | 计数和用途 |
| --- | --- |
| [Engine 语义单测](../../../../engine/test/c-family/fixtures/semantics) | 85 个带标签的场景，包含原始 82 个 `c_semantics` 场景和 3 个额外场景 |
| [C11 返回值依赖题](value-flow/README.md) | 288 组，每组两个判断。考试版和评审版是同一批题的两种导出 |
| [C 和 C++ 返回值依赖题](../../xast-values/README.md) | C 400 组、C++ 400 组，共 1,600 次判断。C 的 400 组已包含上面的 288 组 |

返回值依赖题观察输入变化时返回值是否变化，不使用上述污点 Checker。两套材料不能合并计算检出率。

<details>
<summary>展开首批 82 个场景的细分目录</summary>

| 目录 | 内容 |
| --- | --- |
| `completeness/expression` | 赋值、连续赋值、三目、类型转换、逗号、指针运算、常量、覆盖赋值、sizeof |
| `completeness/pointer` | 取地址、指针复制、通过指针写回、输出参数、两个指针指向同一变量 |
| `completeness/preprocessor` | `#ifdef`、`#if/#else`、头文件保护、宏替换 source、`#ifdef` 中的 case |
| `completeness/cross_file` | 跨文件调用、跨文件返回值、头文件 static inline、extern 全局变量 |
| `completeness/libc_propagation` | strcpy、strcat、sprintf、snprintf、memcpy、strncpy、sscanf、strdup，以及常量拷贝等反例 |
| `accuracy/field_sensitive/array` | 下标区分、初始化列表、二维数组 |
| `accuracy/field_sensitive/struct` | `.`/`->`、字段区分、别名、指定初始化器、嵌套、typedef、结构体指针参数、union |
| `accuracy/context_sensitive` | 参数/返回值传递、多次调用区分上下文、函数指针、回调、递归、全局变量 |
| `accuracy/flow_sensitive` | if/else、while、for、do-while、switch、goto、循环携带依赖、死分支、return 后代码、`while(1){...break;}` |
| `real_api` | 真实 API 的命令注入、格式化字符串、缓冲区溢出、路径穿越、SQL 注入及安全写法 |

</details>
