# YASA C++ 性能与正确性对照

2027 年 1 月 1 日 · macOS ARM64 · 原生 Clang · 默认完整调用图

**新版在 Abseil strings 上的耗时中位数降低了 4.70%。JsonCpp 两轮都少用约 2% 的时间，第二轮波动较大，稳定提速仍未确认。** 两个项目的进程树采样峰值 RSS 均有下降，30 对正式测量中新版均较低。

对 60 份正式结果做了两次核对。在每个项目内，整份调用图逐字节一致。200 对编译单元的 UAST 在统一 Clang 临时地址后完全一致，诊断、状态和预处理内容也一致。两版各通过 208 项测试，未跳过。两个真实目标都返回 `partial`，因而结论限于两版已产出的内容和已测行为。

## 1　结果

A 为 [b29dc6f](https://github.com/JarvisDing-sdu/yasa-engine/tree/b29dc6f97368076c1b846d3986821f96522b8694)，B 为 [eceaf8f](https://github.com/JarvisDing-sdu/yasa-engine/tree/eceaf8f5253025efe365b8ae513134b5996657bb)。[完整版本差异](https://github.com/JarvisDing-sdu/yasa-engine/compare/b29dc6f97368076c1b846d3986821f96522b8694...eceaf8f5253025efe365b8ae513134b5996657bb)跨越四个提交。本轮固定 CLI 配置，衡量整个版本更新的效果。

| 目标 | 单元 | A 中位 | B 中位 | 时间减少 | B 更快 | A → B 峰值 RSS 中位 |
|---|---:|---:|---:|---:|---:|---:|
| Abseil strings | 14 | 6.113 s | 5.826 s | 4.70% | 9/10 | 1,689.9 → 1,637.5 MiB |
| JsonCpp static | 3 | 2.646 s | 2.587 s | 2.23% | 8/10 | 1,428.5 → 1,372.5 MiB |
| JsonCpp 反向复测 | 3 | 2.708 s | 2.650 s | 2.14% | 7/10 | 1,433.8 → 1,370.4 MiB |

时间降幅按 1 − B 中位数 / A 中位数计算。下表先将同一对的 A 耗时减去 B 耗时，再取中位数。两种算法的结果可以不同。MAD 是各配对差值偏离其中位数的绝对值的中位数，未乘缩放系数。

| 目标 | 配对节省中位 | 配对 MAD | 先 A 后 B 的节省中位 | 先 B 后 A 的节省中位 |
|---|---:|---:|---:|---:|
| Abseil strings | 344.0 ms | 80.1 ms | 341.9 ms | 346.1 ms |
| JsonCpp static | 52.1 ms | 43.3 ms | 12.1 ms | 59.3 ms |
| JsonCpp 反向复测 | 97.5 ms | 107.5 ms | 136.8 ms | 58.1 ms |

正式测量前确定了本轮工程判据。每 10 对至少赢 8 对、两种次序的节省中位均为正，且配对节省中位大于配对 MAD。该判据用于筛选稳定收益，不代表统计显著性。Abseil 满足条件。JsonCpp 主测刚过线，因此回归结束后增加一轮反向复测，复测未通过。两轮均完整保留。

## 2　主测的分阶段耗时

单位为毫秒，各项按十次测量的中位数报告。阶段存在包含关系，例如工作进程用时包含建图用时，不能相加。外部耗时包含进程启动和退出开销。

| 记录项 | Abseil A | Abseil B | JsonCpp A | JsonCpp B |
|---|---:|---:|---:|---:|
| 引擎内部总耗时 totalMs | 5,838.5 | 5,490.0 | 2,398.5 | 2,315.0 |
| 前端准备 preprocessMs | 3,436.0 | 3,373.5 | 1,265.5 | 1,211.5 |
| UAST 转换与交接 uastConversionMs | 352.0 | 342.5 | 121.5 | 114.5 |
| 后端进程 workerWallMs | 1,805.5 | 1,706.0 | 923.5 | 917.0 |
| 其中建图 callgraphBuildMs | 915.5 | 875.0 | 457.0 | 448.5 |

Abseil 的前端准备和后端进程用时都下降。JsonCpp 的前端准备时间在主测中 10 对均下降，后端进程时间只有 6 对下降。本轮没有隔离每个提交的贡献。

## 3　正确性核对

| 目标 | 每份图节点 / 边 | 全图一致 | 归一化 UAST 一致 | 每次诊断条数 |
|---|---:|---:|---:|---:|
| Abseil strings | 4,822 / 6,117 | 10/10 对 | 140/140 对 | 213 |
| JsonCpp（含复测） | 1,197 / 2,463 | 20/20 对 | 60/60 对 | 48 |

- 两项目的每次测量都使用原生提取器。400 个正式编译单元实例全部产出 UAST，并全部标为部分转换。退出码均为 2，未出现工作进程异常、入口超时或计时超时。
- Abseil 每次记录 112 条 `unmodeled_system_template`、101 条 `clang_conversion_partial`。JsonCpp 分别为 22 条和 26 条。相同单元的详细诊断列表、次序和重复次数均一致。
- 每轮用同一个空报告路径，主进程退出后归档。整图核对保留所有节点、边、位置及 `callSiteNodehash`。先算原文件摘要，再独立直接比对字节。没有用相同的节点或边数替代整图一致性。
- UAST 仅对四类 Clang 临时地址按首次出现顺序一一编号，保持引用复用关系。主校验对替换后字节取 SHA-256，另一路独立解析 JSON 再比较。两者均保留节点哈希、源位置与数组顺序。
- 两个真实库没有逐边完整真值。同一版本重复运行及新旧版本之间的结果一致，仍可能存在两版共有的漏边或误边。实际正确性另用已知答案的测试检查。

### 已知答案与回归

| 测试文件 | A 通过 | B 通过 | 检验内容 |
|---|---:|---:|---|
| test-clang-engine.ts | 129 | 129 | Clang UAST 求值、重载、回调、类与容器、污点传播等 |
| test-mixed-cli.ts | 29 | 29 | 13 正、13 负、1 个预期失败，以及 2 个回调建图检查 |
| test-mixed-regressions.ts | 10 | 10 | 递归入口、跨文件规则、失败状态等 |
| test-cpp.ts | 9 | 9 | 独立 C++ 入口回归 |
| test-review-regressions.ts | 31 | 31 | C++ 历史正反例 |
| **合计** | **208/208** | **208/208** | 两版各 0 失败、0 跳过 |

五份测试源码在两版中逐字节一致。额外比对 27 个混合项目样例的状态及可用的告警位置和代码流。回调正反例中，两版均在 `main.c` 第 6 行从 `c_dispatch` 连到 `callback.cpp` 第 2 行的 `cpp_callback`。正例各有 1 条告警，反例各为 0，表明本次同时检查了调用关系与数据传播。递归 main 和互递归入口回归也均通过。每版原生提取器 CTest 另通过 1/1 项，未计入 208 项。

## 4　复现条件

- 在 Apple M5、24 GiB 内存、macOS 27.3.1、macOS SDK 26.4.1 上测量。使用 Homebrew LLVM/Clang 23.1.7、CMake 4.5.1、Node.js 25.9.0、npm 11.12.1 和 Python 3.14.5。
- 固定 [UAST 6f10528](https://github.com/JarvisDing-sdu/yasa-uast/tree/6f10528fa45e98312279163ffefbcd25cb128758)。Engine 各自按相同 lockfile 安装并独立构建原生工具。混合项目使用[集成仓 673acd8 的冻结样例](https://github.com/JarvisDing-sdu/yasa-uast-migration/tree/673acd86cccfd1d401104cfc5c5fb24bcd6e0e90/workstreams/c-family/yasa-cpp-extension/fixtures/mixed)。
- 用 [Abseil d7aaad8](https://github.com/abseil/abseil-cpp/tree/d7aaad83b488fd62bd51c81ecf16cd938532cc0a) 的 strings 目标和 [JsonCpp 1.9.6](https://github.com/open-source-parsers/jsoncpp/tree/89e2973c754a9c02a49974d839779b151e95afd6) 的 jsoncpp_static 目标。分别使用 CMake Release 生成的 gnu++17、c++11 编译命令。选取各目标全部单元，一个目标一个链接域。两版共享同一份编译数据库、构建配置和规则内容。
- 每组先预热一对。主测从 AB 开始，复测从 BA 开始，逐对交换顺序，严格串行。正式 60 次，预热另有 6 次。没有筛掉慢轮。每次都是新进程和空报告目录，沿用系统文件缓存，未使用持久建图缓存。
- 主指标取外部单调钟从启动到进程退出的耗时。每约 100 ms 用 macOS ps 采样进程树 RSS 之和，取每次峰值后再取中位数。共享页可能重复计入，也可能漏掉短时尖峰。
- 统一使用原解释器，编译并行度 2，新版后端默认 1。未启用 `--leanGraph`、额外后端并行或持久缓存。仅支持纯 C 的 `SUMMARY` 不适用于本轮。没有同机重测 CodeGraph，不能把历史 Linux 数据与本次 Mac 数据拼成提速倍数。
- 性能测试仅构建调用图。污点分析使用独立的回归用例验收，未测量完整污点扫描速度。

```sh
node --import tsx src/main.ts --language c-cpp \
  --sourcePath "$SOURCE" --compileCommands "$DB" --buildProfile "$PROFILE" \
  --astBackend clang --nativeExtractor required --workerCount 2 \
  --callgraphOnly --dumpAllCG --report "$EMPTY_REPORT"
```
