# YASA 语言前端适配研究

我们希望让一个 Agent 根据语言特性选择解析器、编写转换器，再用真实项目的验证结果改进 UAST 映射。这里汇集了方法、示例和实验记录。

**先看 [一个 Agent 如何完成四步](论文依据与样例.md#一个-agent-如何完成四步)，重点读 [第四步如何决定改哪里](论文依据与样例.md#第四步如何决定改哪里)。** 原树能确定而 UAST 漏掉的行为，由转换器补齐。原树缺少静态信息时，先补上下文。需要根据对象来源或执行路径才能确定的行为，交给 Analyzer 推演。

**写论文先看 [真实项目中如何发现零诊断的遗漏](validation-20261219-perf/论文实验记录.md)**。从数组长度和闭包的反例了解语义验证，再看 [前一轮的 C/C++ 实验](validation-20261219/论文实验记录.md) 与 [智能体怎样分工和复核](validation-20261219/智能体协作记录.md)。整体研究计划见 [8 页《流程与验证》](guides/YASA语言与框架接入研究-流程与验证.pdf)。

| 想了解什么 | 从哪里看 |
| --- | --- |
| 了解研究计划与分工 | [18 页详细指南](guides/collaboration/YASA-guide.pdf) · [协作说明与记录模板](guides/collaboration/) |
| 怎样把流程写进 Skill | [论文依据与四个样例](论文依据与样例.md) · [Skill 主文件](yasa-uast-adapter/SKILL.md) |
| 新语言怎样写转换器 | [选解析器、建立映射、实现与单测](yasa-uast-adapter/references/new-frontend.md) |
| 已有前端怎样迭代 | [C/C++ 导出命令](yasa-uast-adapter/references/c-cpp.md) · [项目反馈与停止条件](yasa-uast-adapter/references/project-feedback.md) |
| 12 月 18 日五项目回归 | [报告](validation-20261218/报告.md) · [统计与版本](validation-20261218/results.json) · [复核步骤](validation-20261218/replay/) · [测试记录与补丁](validation-20261218/evidence/) |
| 12 月 19 日七项目复核 | [源码抽查约定](validation-20261219/replay/expect.md) · [结果](validation-20261219/evidence/results.json) · [复核步骤](validation-20261219/replay/README.md) · [清单与补丁](validation-20261219/evidence/records.zip) |

## 已经验证了什么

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
```

在已配置 Engine、Node.js 和 Clang 的工作区中，可再运行四个 C++ 样例。每个样例分别检查单文件和批量导出。

```bash
bash workstreams/uast-adaptation/demo/run.sh
```

复现两轮差异时，请先核对 [Engine 与 UAST 的基线版本](validation-20261218/results.json)。[Engine 补丁](validation-20261218/evidence/engine.patch)单独保存，包含转换器、消费端及测试修改。补丁已提交至 [Engine c0a789d](https://github.com/JarvisDing-sdu/yasa-engine/commit/c0a789db3c1063a0c91d8bc1862d4f0744ea36c3)，使用该版本时无需再打补丁。详见[复现说明](validation-20261218/replay/README.md)。
