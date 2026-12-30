# 本轮留出检查约定

先选择和构建目标，查看源码，写下以下预期。前端改动固定以后，才第一次用该前端导出这批项目。在这个意义上称为本轮留出。未查证团队历史是否使用过相同仓库，不据此声称团队首次测试。三个目标共 369 条编译命令，包括 189 条 C 和 180 条 C++。

| 目标 | 选它的原因 | 预先约定的源码行为 |
| --- | --- | --- |
| Opus 1.5.2，opus，152 条 | 纯 C、指针写回、位运算和多分支 | `src/opus.c` 的 `encode_size` 在 size < 252 时给 data[0] 赋 size，返回 1。否则先写 252+(size&3)，再把 size 减去第一字节的差右移两位写入第二字节，返回 2。`parse_size` 的四条路径按 len<1、data[0]<252、len<2 和剩余情况排列。通过 *size 分别写入 -1、data[0]、-1 和 4*data[1]+data[0]，分别返回 -1、1、-1 和 2 |
| Google Benchmark 1.9.1，benchmark，19 条 | 模板、lambda、迭代器、标准库和分支 | `src/statistics.cc` 的 `StatisticsMean` 空向量返回 0，正常结果为 StatisticsSum(v) 乘以向量长度的倒数。`StatisticsMedian` 小于 3 个元素时用均值。对副本用 nth_element，奇数返回 *center，偶数在副本开头至 center 间求 max_element，两个元素和除以 2 |
| POCO 1.13.3，Foundation，198 条 | C 与 C++ 混合，一个大目标内的重载、成员和引用 | `Foundation/src/Timespan.cpp` 的 `operator+=` 与 `operator-=` 各两种重载。在同一接收对象修改 _span，区分入参 d 的 _span 和直接传入的 microSeconds。保持加减方向，返回 *this，检查四处源码位置 |

两个官方命令都必须与这些约定一致，分别核对数据库条目和导出结果。检查代码允许顺应实际字段布局，不能用已有输出反推语义预期。抽查无法覆盖所有语法和路径。严格通过要求完整导出、有效文件根、零语法和转换诊断、预先约定的行为通过。仍有转换诊断列为部分保留，关键断言失败或缺失单元列为未通过。若发现问题并据此修改前端，这一批转为开发回归，另留新目标。

Google Benchmark 先用自身配置构建时，Clang 23 因 `-pedantic-errors` 将项目使用的 `__COUNTER__` 扩展视为错误。改用 CMake 配置关闭该项错误升级，保留 `-pedantic` 和编译警告。构建阶段的问题与导出语法诊断分开记录。
