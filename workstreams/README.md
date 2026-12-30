# 工作流目录

## 语言前端适配研究

[研究资料目录](uast-adaptation/)集中保存接入指南、Agent Skill、最小样例和五个真实项目的回归结果。首次阅读推荐[流程与验证](uast-adaptation/guides/YASA语言与框架接入研究-流程与验证.pdf)。

## C 与 C++ 语言支持

两种语言共用预处理、Clang AST 转 UAST 和混合项目验收流程。共同报告和分语言材料集中在 `c-family/`。

- [当前阶段报告](c-family/C与CPP解析器调研与实施规划.md)汇总两条解析路线、真实项目结果和剩余问题。
- [C 扩展](c-family/yasa-c-extension/README.md)包含 C 靶场、回归脚本和 CodeGraph 调用图评测。
- [C++ 扩展](c-family/yasa-cpp-extension/README.md)包含 C++ 与混合语言验收、测试样例和实验数据。
- 历史记录见[早期 Parser 汇总](c-family/C与CPP初期Parser结果汇总.md)和 [11 月 20 日 Clang 转换报告](c-family/Clang-AST-UAST改动报告-20261120.md)。

## Python 迁移

[Python 工作流](yasa-python-migration/README.md)保存从外部 uast4py 迁移到 Node.js 进程内解析的验收、基线与性能记录，也负责 `uast/emitter-Python/` 的 round-trip 验收。

## 本地私人研究

`dl-cross-language-research/` 由独立私有 Git 仓库管理，公开仓库通过 Git 忽略规则排除该目录。公共组件 `engine/` 和 `uast/` 位于集成仓库根目录。
