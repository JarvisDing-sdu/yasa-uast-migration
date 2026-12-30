# 六个库复测，先找回代码，再检查写回

2026-12-22　·　[逐行看修复前后](readings.html)　·　[上轮问题](../validation-20261221-new-projects/README.md)　·　[复核方法](replay/README.md)　·　[实验数据](summary.json)

**六个库的导出从 940 / 1,078 提升到 1,078 / 1,078。** 在前后能直接比较的五个库中，21 个小程序的 64 处读数由 31 处吻合提升到 64 处。最值得关注的是 12 处应该变化的值，旧版有 6 处仍是旧值、6 处未知，修复后全部写对。其余 35 处应该不变的值也都保住了。另有 17 处没有配对的调用前读数。

**对应版本**　Engine [修复前 5f86373](https://github.com/JarvisDing-sdu/yasa-engine/commit/5f863733e3633d1783aaae48416eb8fe45767062) → [修复后 b29dc6f](https://github.com/JarvisDing-sdu/yasa-engine/commit/b29dc6f97368076c1b846d3986821f96522b8694)　·　[比较两版改动](https://github.com/JarvisDing-sdu/yasa-engine/compare/5f863733e3633d1783aaae48416eb8fe45767062...b29dc6f97368076c1b846d3986821f96522b8694)。两次提交在实验结束后按留存补丁生成，源码与测试文件均已按摘要复核。原生提取器版本见[实验清单](evidence/versions.json)。

## 三个问题分别改在哪里

**1　指针和引用写到了哪里？**　HDF5 的 `H5VM_vector_inc` 接受一个计数和两个指针。令 `n = 2`，第一组数为 `[7, 9, 11]`，第二组为 `[3, 5, 8]`。

```c
while (n--)
    *v1++ += *v2++;
```

上轮 UAST 里有循环、解引用、自增和复合赋值，调用方却读回 `[7, 9, 11]`。修复后得到 `[10, 14, 11]`，第二组数也未被改动。[逐行查看](readings.html#hdf5/inc2)

- [Clang 转换器](https://github.com/JarvisDing-sdu/yasa-engine/blob/b29dc6f97368076c1b846d3986821f96522b8694/src/engine/parser/c-family/clang-uast.ts#L2298)检查计数参数和下标的声明，排除取地址、额外写入和复杂跳转。[C Analyzer](https://github.com/JarvisDing-sdu/yasa-engine/blob/b29dc6f97368076c1b846d3986821f96522b8694/src/engine/analyzer/c-family/c/c-analyzer.ts#L2783)只在本次调用能确定次数且为 0 到 8 次时精确执行这类循环，保留最后一次失败判断的副作用。
- [字段读写](https://github.com/JarvisDing-sdu/yasa-engine/blob/b29dc6f97368076c1b846d3986821f96522b8694/src/engine/analyzer/c-family/c/c-analyzer.ts#L345)让 `p->pos++` 和 `(*p).pos++` 访问同一份存储，避免重复执行带自增的接收表达式。补充了有范围检查的整数算术、[比较](https://github.com/JarvisDing-sdu/yasa-engine/blob/b29dc6f97368076c1b846d3986821f96522b8694/src/engine/analyzer/c-family/c/integer-choice.ts#L95)和不改变元素尺度的指针转换。[查看 libxmp](readings.html#libxmp/inside)
- C++ 的 `obj[i]` 可能返回成员的引用。[检查返回路径](https://github.com/JarvisDing-sdu/yasa-engine/blob/b29dc6f97368076c1b846d3986821f96522b8694/src/engine/parser/c-family/clang-uast.ts#L1445)后，由 [Analyzer 记录实际返回的字段](https://github.com/JarvisDing-sdu/yasa-engine/blob/b29dc6f97368076c1b846d3986821f96522b8694/src/engine/analyzer/c-family/c/c-analyzer.ts#L2049)。按值返回、外部对象的引用，以及带额外调用或写入的方法不能套用该规则。[查看 Assimp](readings.html#assimp/component1)

**2　为什么有的项目头文件被漏掉？**　Clang 的 `system_header` 诊断标记会传到嵌套的尖括号包含。现在[预处理](https://github.com/JarvisDing-sdu/yasa-engine/blob/b29dc6f97368076c1b846d3986821f96522b8694/src/engine/parser/c-family/compiler-preprocess.ts#L162)核对 `-I` 与系统搜索路径，[行号映射](https://github.com/JarvisDing-sdu/yasa-engine/blob/b29dc6f97368076c1b846d3986821f96522b8694/src/engine/parser/c-family/source-map.ts#L169)核对真实依赖和原始包含指令。明确解析到同一用户目录时才恢复这类头文件。没有按项目名、库名或函数名特判。

Assimp 的项目头文件函数体按单元统计，从 **48,672 / 103,456** 恢复到 **103,456 / 103,456**。找回的 54,784 次出现涉及 204 个单元，按文件和行号去重后为 38 个头文件的 489 处。34 处以前从未出现，另外 455 处只在部分单元中出现。相同文件和行号还要有相同的函数名才计作命中。[逐位置记录](header-lines.csv)

**3　为什么 Jolt 一棵树也没导出？**　原入口在调用 Clang 前就拒绝了编译参数。现在[参数检查](https://github.com/JarvisDing-sdu/yasa-engine/blob/b29dc6f97368076c1b846d3986821f96522b8694/src/engine/parser/c-family/compiler-export-options.ts#L15)接受 `-ffp-model=precise`、`-mf16c`、`-mlzcnt` 和 `-mfpmath=sse` 等经过校验的选项，保留原值交给 Clang。[测试](https://github.com/JarvisDing-sdu/yasa-engine/blob/b29dc6f97368076c1b846d3986821f96522b8694/test/c-family/parser/test-compiler-dump.ts#L12)还检查了拼写错误和附加参数。Jolt 的 138 个单元全部导出，仍全部带有转换诊断。

## 两种质量要分开看

六个库按上轮 CMake 目标构建，用同一入口 `--language c-cpp --astBackend clang`，以 `--dumpAllAST` 批量导出并用 `--dumpAST` 逐单元复核。本次 1,078 个单元实际都走了原生提取器。主文件共 755,365 行。全部树根为 `CompileUnit`，语法诊断为 0，另有 6,133 条编译器警告。

| 选定库目标 | 修复前导出 | 修复后导出 | 无转换诊断 | 部分转换 | 配对读数吻合，前 → 后 |
| --- | ---: | ---: | ---: | ---: | ---: |
| libxmp 4.6.2 | 175 | 175 / 175 | 174 | 1 | 2 → 9 / 9 |
| libsndfile 1.2.2 | 92 | 92 / 92 | 92 | 0 | 10 → 18 / 18 |
| HDF5 1.14.5 | 349 | 349 / 349 | 349 | 0 | 15 → 21 / 21 |
| OpenAL Soft 1.23.1 | 92 | 92 / 92 | 6 | 86 | 4 → 4 / 4 |
| Assimp 5.4.3 | 232 | 232 / 232 | 12 | 220 | 0 → 12 / 12 |
| Jolt Physics 5.2.0 | 0 | 138 / 138 | 0 | 138 | 仅修复后 6 / 6 |
| **合计** | **940** | **1,078 / 1,078** | **633** | **445** | **五库 31 → 64 / 64** |

- **C 有 618 / 620 个单元无转换诊断，C++ 为 15 / 458。** 445 个部分转换单元包括原来的 303 个、恢复导出的 138 个 Jolt 单元，以及恢复头文件后新出现诊断的 4 个 Assimp 单元。最常见的是模板依赖名称、成员和初始化。一个头文件中的问题可能重复计入许多单元。[逐单元诊断](units.csv)
- **结构核对**　另用相同构建参数调用 Clang，按位置核对主文件里的定义、返回、赋值、自增自减和简单直接调用。C 对齐 86,676 / 86,676 组，C++ 对齐 43,712 / 43,715 组。缺少的[三组](main-misses.csv)是 OpenAL `panning.cpp` 第 821–823 行的 `static_assert`，每行包含两次编译期 `al::size`。六库头文件共核对 259,583 次函数体起始行，去重后 7,699 处，均命中。该统计不区分同一行同名函数的所有实例。
- **严格一致性**　规范化计时和地址后，903 / 1,078 棵树严格一致。Assimp 有 39 棵的表达式等节点标识复用关系不同。Jolt 有 136 棵内容不同，其中 106 棵的符号顺序不同。全体单元的主文件五类操作集合、头文件函数体位置与名称、转换诊断计数、修饰符号名及其出现次数一致。不能据此推断整树等价。
- **缓存对照**　有差异的 175 个单元批量导出时都用了预编译头，另有 589 个复用后严格一致。[单独复核](replay/cache_pair.py)时，`PhysicsMaterial.cpp` 单独运行两次的树一致。在同一进程先处理 `Factory.cpp` 并复用预编译头后，`Core.h` 第 452 行类型别名在预处理文本中的结束列从 26 变为 22。原文件和行号相同。这个试验只解释了一处位置差异，其余差异需要另查。

## 回归和证据边界

[真实库样例与最小对照](values.csv)分开计分。真实库共 24 个程序、70 处读数，含 Jolt 新增的 6 处。原有 42 个最小对照由 108 / 150 提升到 150 / 150。[新增 35 个边界样例](replay/repair_cases.py)命中 73 / 73。合计 101 个程序、293 处读数，原生和命令行两种提取方式都与编译运行相符。9 个程序仍带转换诊断。另复测上轮 223 个程序，两种提取方式均通过 751 / 751 个候选值集合检查。

Engine 类型检查通过，选定的前端 341 项、语义 317 项、C++ 9 项和混合回归 41 项共 **708 项通过，无跳过**。其中本轮新增 13 项。中间版本曾把带副作用的返回引用方法也按纯字段选择处理，一项测试失败。收紧条件后重跑，保留了[失败与修订记录](evidence/iterations.tar.xz)。

这是在已知反例上修复和复测。真实函数只运行了指定输入，不能推算整库语义正确率、污点检出率或调用图精确率。同上轮重建相比，2,976 份主文件与头文件中，只有 HDF5 生成的 `out/src/H5build_settings.c` 摘要改变。经归一化的编译参数和本次核对的 Clang 结构参考均相同。本轮配对程序使用相同的源码、配置和实测值。

[版本与文件摘要](evidence/versions.json)　·　[增量补丁](evidence/engine.patch)　·　[可复核命令](replay/README.md)　·　[数据摘要](summary.json)
