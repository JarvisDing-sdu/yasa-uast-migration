# YASA 语言前端适配研究

我们希望让一个 Agent 根据语言特性选择解析器、编写转换器，再用真实项目的验证结果改进 UAST 映射。这里汇集了方法、示例和实验记录。

**六库修复复测**　[为什么树导出来了，变量还是旧值？](validation-20261222-repairs/README.md) 1,078 个编译单元全部导出，Assimp 先前缺失的 489 处头文件函数体均已找到。五库 64 处配对读数由 31 处吻合升至 64 处，整库仍有 445 个单元带转换诊断。[逐行看写回结果](validation-20261222-repairs/readings.html)　·　[复核命令](validation-20261222-repairs/replay/README.md)

**修复前的六库基线**　[UAST 导出了哪些结构，调用方读到了什么？](validation-20261221-new-projects/README.md) 当时主文件的五类操作几乎全部对齐，Assimp 的 38 个项目头文件仍有缺失，HDF5 的部分写入还会读到旧值。[旧版离线对照](validation-20261221-new-projects/readings.html)

**组合语义回归**　[语法树没变，为什么读数从 1 变成了 183？](validation-20261221-semantics/README.md) 从 C 的短路求值、同名字段，到 C++ 作用域退出时的两次析构。打开[223 个程序的逐行对照页](validation-20261221-semantics/readings.html)，点“两次析构”切换中间版，或点“只改字段名”看配对复核。

**数组读写**　[两次写入之后，哪个旧值还可能出现？](validation-20261221-branches/README.md) 用 106 个 C/C++ 小程序检验条件与写入位置。打开[逐行对照页](validation-20261221-branches/readings.html)，切换输入，比较实测值、旧版和修复后的候选值。

**只读指针**　[数组写对了，为什么读不出来？](validation-20261221/README.md) Leptonica 的宏先写后读同一元素。R12 算对了写入，读回却是未知。R13 只调整分析器对只读指针的处理。打开[交互对照页](validation-20261221/readings.html)，可切换 152 个程序，逐行对照原生执行和各版本的读数。

**上轮案例**　[调用图里已有这次调用，数组为什么没变？](validation-20261220-references/opensubdiv/README.md) 从 OpenSubdiv 的真实头文件追到构造函数和成员模板，再用换位、共享数组和省略调用检验修复。[十个头文件驱动的交互对照页](validation-20261220-references/opensubdiv/readings.html)和 [137 个小程序的逐行读数](validation-20261220-references/examples.html)均可下载后离线打开。

**先看 [一个 Agent 如何完成四步](论文依据与样例.md#一个-agent-如何完成四步)，重点读 [第四步如何决定改哪里](论文依据与样例.md#第四步如何决定改哪里)。** 原树能确定而 UAST 漏掉的行为，由转换器补齐。原树缺少静态信息时，先补上下文。需要根据对象来源或执行路径才能确定的行为，交给 Analyzer 推演。

**写论文先看 [四个关键发现、样本划分和对应提交](validation-20261220-behavior/README.md)。** 再看 [树导出来了，程序里的值走对了吗？](validation-20261220-behavior/论文实验记录.md)，里面有源码示例、前后读数和九个项目的明细。研究计划见 [8 页《流程与验证》](guides/YASA语言与框架接入研究-流程与验证.pdf)，早期分工见 [智能体协作记录](validation-20261219/智能体协作记录.md)。

| 想了解什么 | 从哪里看 |
| --- | --- |
| 了解研究计划与分工 | [18 页详细指南](guides/collaboration/YASA-guide.pdf) · [协作说明与记录模板](guides/collaboration/) |
| 怎样把流程写进 Skill | [论文依据与四个样例](论文依据与样例.md) · [Skill 主文件](yasa-uast-adapter/SKILL.md) |
| 新语言怎样写转换器 | [选解析器、建立映射、实现与单测](yasa-uast-adapter/references/new-frontend.md) |
| 已有前端怎样迭代 | [C/C++ 导出命令](yasa-uast-adapter/references/c-cpp.md) · [项目反馈与停止条件](yasa-uast-adapter/references/project-feedback.md) |
| 12 月 18 日五项目回归 | [报告](validation-20261218/报告.md) · [统计与版本](validation-20261218/results.json) · [复核步骤](validation-20261218/replay/) · [测试记录与补丁](validation-20261218/evidence/) |
| 12 月 19 日七项目复核 | [源码抽查约定](validation-20261219/replay/expect.md) · [结果](validation-20261219/evidence/results.json) · [复核步骤](validation-20261219/replay/README.md) · [清单与补丁](validation-20261219/evidence/records.zip) |
| 12 月 20 日九项目与读写验证 | [实验记录](validation-20261220/论文实验记录.md) · [结果](validation-20261220/evidence/results.json) · [复核步骤](validation-20261220/replay/README.md) · [记录与补丁](validation-20261220/evidence/records.zip) |
| 12 月 20 日实际行为验证 | [实验记录](validation-20261220-behavior/论文实验记录.md) · [303 组逐行对照](validation-20261220-behavior/evidence/examples.html) · [逐例数据](validation-20261220-behavior/evidence/cases.csv) · [结果](validation-20261220-behavior/evidence/results.json) · [复核与复跑](validation-20261220-behavior/replay/README.md) |

## 已经验证了什么

12 月 21 日的[数组读写实验](validation-20261221/README.md)在同一组 152 个 C/C++ 程序上复核了 912 个位置。R12 有 18 个值未确定，R13 全部与原生执行一致。这些小程序的正确率不能外推到九个项目的全部语义。项目级导出结果另见 [472 个编译单元](validation-20261221/units.csv)。

12 月 20 日至 21 日，[第三轮行为验证](validation-20261220-references/README.md)中，旧版零诊断的 80 个受控程序有 66 个出现读数偏差。在 OpenSubdiv 的两段原始模板中，修复前后诊断数相同，具体实例的 14 个写入读数却从全部不符变为全部吻合。这两项结果说明需要分别测量转换诊断、调用目标和实际读回的值。

12 月 20 日，126 组受控构建的来源判断从 505/823 提高到 823/823。最终版本冻结后又增加 36 组构建，540 个观察位置的来源和数值同时吻合。九个真实项目导出 472/472，C++ 中 169/200 个单元仍有转换缺口。小程序上的正确数不代表真实项目整体准确率。

2026 年 12 月 18 日，我们使用现有 C/C++ 前端，在 libgit2、libxml2、LevelDB、RE2 和 Box2D 上跑了两轮。每轮 348 个编译单元全部导出，语法诊断为零。修正智能指针数组的下标映射后，RE2 的写入位置诊断由 68 次降到 18 次。三个 C++ 项目仍有 85 个单元是部分转换。

12 月 19 日，三个开发项目和四个额外项目共导出 498/498 个编译单元。两个纯 C 项目通过严格检查，C++ 仍有 394/412 个单元部分转换。十个抽查函数的单文件和批量结果均符合预期。**还未验证从零自主接入一门新语言的能力，C++ 尚未通过完整语义验收。**

随后对 8 个 C 目标的 588 个编译单元检查了预编译头复用。批量导出与逐个导出的差异从 14 个单元降到 0 个。120 处结构体、联合体初始化中，字段顺序吻合的从 64 处升至 120 处。完整数据见 [本轮记录](validation-20261219-perf/论文实验记录.md) 和 [复核方法](validation-20261219-perf/replay/README.md)。这项检查只覆盖所列语义。

## 怎样复核

在集成仓库根目录执行。以下检查只使用 Python 3 标准库，不需要重新下载项目。

```bash
BASE=workstreams/uast-adaptation
python3 -B "$BASE/validation-20261218/replay/check-records.py"
python3 -B "$BASE/validation-20261218/replay/check-gates.py" "$BASE/yasa-uast-adapter"
python3 -B "$BASE/validation-20261219/replay/check_records.py"
python3 -B "$BASE/validation-20261219-perf/replay/check_records.py"
python3 -B "$BASE/validation-20261220/replay/check_records.py"
# 实际行为验证使用 Python 3.12 及以上版本
python3 -B "$BASE/validation-20261220-behavior/replay/verify.py"
# 数组读写验证使用 Python 3.14
python3 -B "$BASE/validation-20261221/replay/verify.py"
```

在已配置 Engine、Node.js 和 Clang 的工作区中，可再运行四个 C++ 样例。每个样例分别检查单文件和批量导出。

```bash
bash workstreams/uast-adaptation/demo/run.sh
```

复现两轮差异时，请先核对 [Engine 与 UAST 的基线版本](validation-20261218/results.json)。[Engine 补丁](validation-20261218/evidence/engine.patch)单独保存，包含转换器、消费端及测试修改。补丁已提交至 [Engine c0a789d](https://github.com/JarvisDing-sdu/yasa-engine/commit/c0a789db3c1063a0c91d8bc1862d4f0744ea36c3)，使用该版本时无需再打补丁。详见[复现说明](validation-20261218/replay/README.md)。
