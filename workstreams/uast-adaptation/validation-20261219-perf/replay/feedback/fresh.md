# 第二组独立项目的检查约定

先固定源码包和以下检查，再导出 UAST。具体版本和 SHA-256 见 [sources.txt](sources.txt)。对每个构建目标验证实际生成的对象文件，按 CMake 编译数据库和 Ninja 依赖选取 C / C++ 记录。Zstandard 构建还包含一项汇编，单独列出，不进入 C / C++ 分母。

| 源码和目标 | 源文件 | 对照源码必须保留的内容 |
| --- | --- | --- |
| yaml-cpp · yaml-cpp | src/node_data.cpp | 78 行 set_null 先设置 m_isDefined 再写入 Null。83 行 set_scalar 的第二次写入是 Scalar，第三次赋值把 scalar 交给 m_scalar。两个枚举值的绑定应可区分 |
| Abseil · flags_parse 及其依赖 | absl/strings/ascii.cc | 220 和 225 行的 AsciiStrToLower、AsciiStrToUpper 传入 dst、src、n。两个 AsciiStrCaseFold 调用应分别关联 false 和 true 的实例，不能只按函数名判相同 |
| Draco · draco_static | src/draco/core/decoder_buffer.cc | 29 行双参数 Init 调用 33 行三参数重载并补入当前 bitstream_version_。后者依次写入 data_、data_size_、bitstream_version_ 和 pos_，最后一个为零 |
| Zstandard · libzstd_static | lib/compress/hist.c | HIST_count_simple 的空输入分支写回零，循环按 count[*ip++]++ 顺序处理下标和计数并写回最大符号。HIST_countFast_wksp 在 sourceSize 小于 1500 时转给前者，四个参数的顺序和引用都应保留 |

每项都查批量和单文件结果。对全量另查编译参数、根节点、语法与转换诊断、原生前端选择、单文件与批量的一致性。检查脚本如果错误假设节点的存储方式，单独记录并根据原代码校准。若根据这些项目继续修改转换器，则它们在后续轮次中属于开发或回归集。
