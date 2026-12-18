# YASA 接入研究协作包

先读[《YASA 新语言与框架接入指南》](YASA-guide.pdf)。PDF 便于批注，guide.html 是可离线阅读的同版正文。目录与页脚可以跳转。源码链接需要联网和相应仓库的读取权限。

## 复核两个示例

1. 将终端切换到本说明所在的目录，执行以下两行。
```bash
D="$PWD/demo"
python3 "$D/prepare.py"
```
2. 保持同一个终端，切换到已配置依赖的 YASA 项目的 engine 目录。确保 Node.js、tsx、Clang 和 Clang++ 已就绪，执行下面的命令。输出文件名需要尚未存在，重复实验时改用新路径。
```bash
node --import tsx src/main.ts --language c-cpp --dumpAST --sourcePath "$D/sample.c" --compileCommands "$D/compile_commands.json" --report "$D/one.json"
node --import tsx src/main.ts --language c-cpp --dumpAllAST --sourcePath "$D" --compileCommands "$D/compile_commands.json" --report "$D/trees"
```
3. 对照第 2、5 页和 evidence/export-excerpts.json。两棵 UAST 都应具有 CompileUnit 根。在 C 的 label 中看 copy_text 的参数 name，在 C++ 的 score 中看 weight 的默认值 2。不同机器的绝对路径、entryId 和实际前端可以不同。两段程序仅用于导出，无需链接成可执行文件。

## 证据范围

- export-excerpts.json 只保留演示用的关键字段。硬件、编译器或版本变化会影响结果。
- history.json 包含 2026 年 12 月 16 日两次不同历史运行的相关分组。历史提交归属未重新证明，不能替代新版本测评。12 月 17 日大项目 UAST 复测的明细在 PDF 第 6 页下方的固定版本链接里。
- PDF 未报告新的污点评分、框架验证结论、CVE 实验或官方验收。附包不包含第三方仓库和工具链。

## 两人分工

01 在看工具输出之前，独立完成参考链路表。每条链路标明证据。存在分歧的保留为待复核，定稿后保存只读副本与版本号。
02 逐题表每行只填一次运行的一个题目。完成状态、报告与否和链路是否一致分别填，未完成不填阴性。
03 每种工具的每一次实验填写汇总表。注明计分分母、时间边界、原始报告位置。无可用分母写“未定义”。
04 验收表预置了待核对的项目。先约定条件，记录支持范围与例外，最后由复核者签字。表格是 UTF-8 CSV，可用电子表格打开。
