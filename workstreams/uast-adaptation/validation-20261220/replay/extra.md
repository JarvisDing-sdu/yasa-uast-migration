# 追加验证范围

OpenEXR 首次完整运行有两个超大文件导出失败，转入修复组。保留初测记录。Leptonica 的首次独立结果不变。

新留出的 C++ 目标为 [meshoptimizer v0.22](https://github.com/zeux/meshoptimizer/tree/v0.22) 的静态库，不含 demo、gltfpack。以构建目标的全部 C++ 编译命令为分母。读取源码后、首次导出前预定下列检查。

- `vfetchoptimizer.cpp` 的 `meshopt_optimizeVertexFetchRemap` 从 `indices[i]` 读取下标，仅当 `destination[index] == ~0u` 才写入 `next_vertex++` 的旧值，最终返回计数。
- `meshopt_optimizeVertexFetch` 的局部引用 `remap` 绑定到 `vertex_remap[index]`，首次分配时写入旧计数，再用 `remap` 更新 `indices[i]`。

对 OpenEXR 的两个大文件，逐项比较原始表与 UAST 初始化列表的元素数量、下标、顺序和整数值。此检查由首次导出失败引出，属于追加回归。
