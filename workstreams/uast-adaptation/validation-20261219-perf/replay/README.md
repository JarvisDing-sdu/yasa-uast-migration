# 如何复核论文中的 C/C++ 转换结果

先读 [论文实验记录](../论文实验记录.md)。这里只说明怎样区分版本和复核数字。报告使用已经存在的 C/C++ 前端。不同轮次重复出现的单元不能相加当作独立样本。

## 先检查已有证据

在集成仓库根目录运行下列命令。检查使用 Python 标准库，请保留断言。无需下载开源项目。

```bash
N=workstreams/uast-adaptation/validation-20261219-perf
(cd "$N/evidence" && sha256sum --check SHA256SUMS)
python3 -B "$N/replay/check_records.py"
```

[结果索引](../evidence/results.json) 中的 `environment` 保存工具链和仓库版本，`snapshots` 把每一轮关联到一份完整补丁。[归档](../evidence/records.zip) 包含去除本机路径的编译命令、阶段补丁、日志、导出指纹和检查记录。补丁分别以记录的 Engine 提交为起点，不能逐个叠加。归档没有收录项目源码、二进制程序和全部原始 UAST。离线命令复算记录中的计数和关联关系，不会重新执行 Clang。

| 要核实的结论 | 对应记录 |
| --- | --- |
| 22 个项目的同版结果 | `quality`、`qualitydev`、`qualityextra` 共用一版转换器 |
| 随后四个项目的输入与预期 | [项目和代码位置](feedback/further.md)，各次补测按 `snapshots` 区分 |
| C 的声明和初始化 | `cproof`、`anonymous`、`external`、`matched` 对照相同 588 个单元。核对程序见 [verify_changes.py](feedback/verify_changes.py) |
| C++ 模板实例 | `nested` 与 `packid` 对比。按 [模板实例说明](feedback/packs.md) 检查，并保留原始指纹差异 |
| 性能 | `formal` 目录仅对应最初 10 个构建目标的两版对照，不能表示最后版本的耗时 |

## 需要重新导出时

使用 [项目版本清单](sources.txt)、[追加清单](feedback/sources.txt) 和 [后续四项](feedback/further.txt) 中的版本及哈希。按对应的 `build.sh` 准备 Clang 的编译数据库。数据库内容应和该目标实际编译的源文件及参数相符。记录里的绝对路径用占位目录替换，换机器需重建数据库。另有一批仅完成构建准备的目标，清单为 `feedback/latest.txt` 和 `feedback/dependency.txt`，没有计入导出结果。

- [stage.py](stage.py) 只重建首轮性能对照的两份源代码和原生提取器。运行需要独立临时目录 `D`、集成仓库根目录 `ROOT`、与记录一致的 Clang 开发环境和已安装的 Engine 依赖。
- [run_round.sh](run_round.sh) 以 `--language c-cpp --dumpAllAST` 导出目标。[standalone.cjs](standalone.cjs) 逐条使用 `--dumpAST` 复核。[fingerprint.cjs](fingerprint.cjs) 保留引用关系、位置和顺序，消除进程内地址及运行耗时的影响。额外的结构解释不改变原始比较结论。
- [字段访问](feedback/fields.md)、[初始化](feedback/initializers.md)、[预编译头](feedback/repeated.md) 分别说明检查对象。独立参考由 [clang-locals.cpp](feedback/clang-locals.cpp) 在原始编译输入上生成。按函数、位置、次数和声明交叉核对。Clang 同时参与两边，不能证明 Clang 自身完全正确。
- [第二轮记录](feedback/README.md) 中的 `latest` 是历史阶段名。它不指向当前 Git 分支。
