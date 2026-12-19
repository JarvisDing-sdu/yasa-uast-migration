# 第二轮如何复核

本轮把已检查过的 13 个目标继续用作回归，另留 4 个目标检查新代码。版本标识见上级 [复核说明](../README.md)。运行前先按其中的步骤准备 Engine 副本、编译器和临时目录，以下命令也在仓库根目录执行。核对已有结果无需下载或编译项目。

## 1　先看源码，再写检查

- [两类待修复行为](expect.md) 包含同名基类和按值捕获异常。[qualified.cpp](qualified.cpp) 和 [catches.cpp](catches.cpp) 用独立的短例子限制修改的范围。
- [四个新项目的 8 个函数](fresh.md) 由源文件确定预期值。检查内容包括成员写入顺序、函数模板实参、重载声明绑定、两个后缀自增和指针写回。该组检查只覆盖明确列出的行为。

```bash
F="$N/replay/feedback"
bash "$N/replay/fetch.sh" "$F/sources.txt"
bash "$F/build.sh" all yaml abseil draco zstd
```

CMake 和 Ninja 先构建目标，然后按实际生成的对象文件选出编译记录。编译数据库保留每项的完整参数。Zstandard 的汇编文件仍参与构建，检查时单列。

## 2　从短例子回到整个构建目标

```bash
dev="haru xlsx webp recast geographic spatial taglib zxing flatbuffers bullet"
previous="opus benchmark poco"
new="yaml abseil draco zstd"
(
  export ROOT="$D/latest-root"
  python3 -B "$F/probe.py" latest
  bash "$N/replay/run_round.sh" latest $dev $previous
  node "$F/compare.cjs" latest $dev $previous
  bash "$N/replay/run_round.sh" fresh $new
)
```

`probe.py` 用两条官方命令检查正反例。`compare.cjs` 读取上一轮和本轮的树，先查整树指纹，再在变化处核对修复前提、位置和诊断变化。只有被确认的改动才能在比较时还原。源文件、字段、参数、声明关联或其它节点出现未解释差异时应停止并调查。每个项目还要按上级说明用 `standalone.cjs` 逐项复核单文件导出。

## 3　复测时间

```bash
python3 -B "$F/measure.py" latest prepare
python3 -B "$F/measure.py" latest run
python3 -B "$F/measure.py" latest summary
```

使用相同的原始基线、编译数据库、4 个 worker 和交错顺序。每次为导出创建全新目录。计时结束后再核验该次结果。重复实验应使用新的临时目录。不要把一次试跑或单独一个阶段的累计耗时写成用户等待时间。
