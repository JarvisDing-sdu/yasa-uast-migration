# C++ 两版复核包

## 先看已有数据

主报告见 [README.md](README.md)。所有数值来自同一台 Mac。表中的耗时降幅按两版外部耗时中位数计算。每对之差另列，先做差再取中位数，两者一般不同。

| 路径 | 内容 |
| --- | --- |
| evidence/runs.csv、pairs.csv、statistics.csv | 主测的 40 次测量、20 对差值、各阶段统计。每项目 10 对，顺序 AB 和 BA 各半。 |
| evidence/repeat-runs.csv、repeat-pairs.csv、repeat.json | JsonCpp 独立复测。第 11 对为复测预热，正式统计取第 12 到 21 对。 |
| evidence/parity.json | 每轮整图原始 SHA-256、各单元归一化 UAST 与预处理内容摘要、诊断、运行状态、同版与跨版核对记录。 |
| evidence/regression.csv、regression.json | 5 个测试文件各自的 SHA-256、测试名、两侧状态及退出码。 |
| evidence/mixed-traces.json | 混合样例的结果、告警位置及代码流经过的文件和行号。仅对比选定字段。 |
| evidence/measurements/（未入仓） | 每次采样的 metrics、清单与阶段计时（含预热，330 个文件 / 3.2 MiB）；为控制仓库体积未直接提交，汇总数据已完整保存在上方 CSV/JSON 中。 |
| evidence/inputs/ | 两组 CMake 目标编译参数、选择表。因绝对路径经过替换，请用 prep/inputs.py 重新生成本机输入。 |
| evidence/graphs/（未入仓） | 各项目第一轮 A 的调用图副本（16.5 MiB）；为控制仓库体积未直接提交，所有原始 SHA-256 摘要保存在 `evidence/parity.json`。 |
| prep/protocol.txt | 主测前确定的顺序、判据与比较范围。 |
| SHA256SUMS | 在本目录执行 `shasum -a 256 -c SHA256SUMS` 核对本目录全部已提交文件。 |

## 重跑

推荐用有 Homebrew LLVM 23 和 Apple Command Line Tools 的 macOS ARM64，需 git、Node.js、npm、cmake、Python 3.14、Bash 及网络。预留约 15 GiB 空间，用全新解压目录。运行 `bash reproduce.sh`。这会取固定提交，分别构建原生工具、UAST 解析器、Engine 依赖与目标库，再执行预热、40 次主测、正确性检查、回归与复测。不会向远端写数据。脚本针对本次 Mac 路径和命令编写，LLVM 前缀固定为 /opt/homebrew/opt/llvm。不要与其他测量同时运行。

- 脚本按当前目录重新生成绝对路径、编译数据库与单元标识。原始图哈希包含路径，只在同一轮同一路径内比较。不要拿另一目录的哈希与这份存档直接比较。
- 每次计时止于主进程退出，随后把 active-report 移到对应轮次的 report 子目录。所有正式测量启动时使用同一空路径。首次预热在不同目录，排除在主测之外。
- 结果生成在 bench/ 与 raw/ 下。原始数据与复测轮次保持分离。路径中的 A 和 B 分别表示旧版与新版，数字为配对编号。
- 预期两个真实库的主测会保留 partial 与退出码 2。run.py 对任何非完整分析返回非零，外层脚本保留报告后继续，并由 check.py 单独检查退出码与状态是否匹配、产物是否存在、比对是否一致。
- check.py 先按每个单元内出现顺序一一重命名 Clang 临时地址。仅处理 id、clangDeclarationId、declarationId、specializationDeclId 四类十六进制引用，保留地址复用关系。其余字节与 nodehash 都参与散列。它比较根和各单元诊断、次序、出现次数以及域状态。未声称所有原生中间文件一致。
- 回归使用相同测试源码，混合项目使用集成仓库固定提交的 gold.json。部分用例按自身要求预期 partial 或失败。通过表示符合预期。不要将测试项计为真实项目的漏洞数量。
- 同一进程树内的 RSS 求和可能重复计算共享页，也会错过 100 毫秒采样间隔内的尖峰。其数值并非操作系统的精确峰值。
- 运行脚本已经在原工作目录分步执行；重新获取源码和串起全部步骤的复现入口做过静态检查，未在另一台机器复跑。

## 计数与补充核对

- 主测含 20 对，反向复测 10 对。另有两个项目各 1 对初次预热，JsonCpp 在复测前又预热 1 对。预热不参与统计或正式一致性判断。初次预热的原始脚本将非零退出码统一标记为 failed，因此这 4 份预热 metrics 的 failed 为 true，同时记录了 partial。正式测量前已将预期的 partial/2 与运行错误分开，CLI 参数保持一致。
- evidence/independent.json 记录第二套校验的结果。bench/independent.py 对整图直接比较字节，对各单元 UAST 独立解析 JSON 并保留地址的一一对应关系。原始扫描结果保留在本地工作目录的压缩档内，便携包中没有打包全部 AST、源码副本或依赖。
- statistics.csv 的 output_bytes 是递归累计的文件逻辑长度，包含硬链接的不同路径，不能解读为真实磁盘占用或写入量。
- warm-jsoncpp、warm-abseil 分别存放第一轮预热，第二轮的预热位于 jsoncpp/11A、11B。CSV 中以 MiB 表示 RSS，时间列的单位为秒或列名所示的毫秒。
