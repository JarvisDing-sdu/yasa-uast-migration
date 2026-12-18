# C/C++ 前端的核查位置

从包含 `engine/` 与 `uast/` 的仓库根目录查找以下文件。其他语言按自身的导出实现检查，不要套用编译数据库、字段名或根节点约定。

| 要查什么 | 文件与依据 |
| --- | --- |
| 入口及构建范围 | `engine/docs/c-family.md`，`engine/src/interface/compiler-dump.ts` 的 `dumpEntry` 和清单写出逻辑 |
| 语言、编译参数和头文件 | `engine/src/engine/parser/c-family/` 下的 `compilation-database.ts`、`compiler-preprocess.ts` 和 `source-map.ts` |
| 原树到 UAST | 同目录的 `c-family-ast-builder.ts` 与 `clang-uast.ts`。检查实际使用的前端及回退原因，避免用请求的模式代替实际路径 |
| 测试 | `engine/test/c-family/parser/test-clang-uast.ts` 可参考断言写法。旧测试若出现旧语言参数，当前命令以统一入口为准 |

## 运行示例

在 `engine/` 中执行。先将 PROJECT、UNIT、DB、OUT 设为绝对路径，分别表示源码根目录、单个源文件、可信的编译数据库、已创建且用于本轮的空目录。请勿预建 `unit.json` 或 `batch/`。只运行获准的范围。

没有现成数据库时，以下示例只用于独立的 C++17 小样例。将 PROJECT 指向只含该组 `.cpp` 文件的目录，UNIT 指向其中一个文件。真实项目使用其构建系统给出的配置，不能删除宏和头文件参数来换取导出成功。

```bash
OUT=$(mktemp -d)
DB="$OUT/compile_commands.json"
CXX="${CXX:-$(command -v clang++)}"
python3 - "$PROJECT" "$DB" "$CXX" <<'PY'
import json, sys
from pathlib import Path
project, db, compiler = sys.argv[1:]
files = sorted(Path(project).glob("*.cpp"))
if not files:
    raise SystemExit("no .cpp files")
rows = [dict(directory=project, file=str(f),
             arguments=[compiler, "-std=c++17", "-c", str(f)]) for f in files]
with open(db, "x", encoding="utf-8") as out:
    json.dump(rows, out, indent=2)
PY
"$CXX" -std=c++17 -E "$UNIT" -o "$OUT/probe.ii"
"$CXX" -std=c++17 -fsyntax-only -Xclang -ast-dump=json "$OUT/probe.ii" > "$OUT/clang.json"
```

上一步的 `clang.json` 供独立对照。YASA 使用下面的命令读取数据库和源码。

```bash
node --import tsx src/main.ts --language c-cpp --dumpAST \
  --sourcePath "$UNIT" --compileCommands "$DB" --report "$OUT/unit.json"
node --import tsx src/main.ts --language c-cpp --dumpAllAST \
  --sourcePath "$PROJECT" --compileCommands "$DB" --report "$OUT/batch"
```

同一文件有多个不同配置时，单文件用 `--cCompileEntry` 指定对应条目。若限定构建目标，保持构建配置一致。每次用新的报告路径。当前默认 Clang 路线在完整声明上下文中处理项目代码。不要从预处理文本的位置猜测原始列号。

从单文件产物的 `_meta.compilerDump.frontend` 或批量清单的 `results[].frontend` 读取 `actual` 和 `reason`。若为 `cli-fallback`，如实记录回退原因。核对编译器与原生提取器是否匹配，未经允许不要更改项目工具链。

将 `_meta.compilerDump.compilerStderr` 中的编译器警告与语法、转换诊断分列。比如参数未使用的警告不能直接算成语法错误。判断它是否改变了此例的输入或预期行为，并保留原文。

## 清单核查

对本仓库 C/C++ 批量导出的 `manifest.json`，在本 Skill 目录下运行下面的只读脚本。EXPECTED 是按源码范围、构建配置和去重规则独立得到的单元总数。未知时省略整个 `--expected` 参数，结果只能反映清单内部一致性。

```bash
python3 scripts/check_dump.py "$OUT/batch/manifest.json" --expected "$EXPECTED"
```

脚本逐个读取产物，核对根、单元身份、语法诊断和 Clang 转换诊断的一致性。初测时保留所有计数。严格复核时加 `--strict`，必须给出独立的 `--expected` 并能读取原树。

| 退出码 | 判断 |
| --- | --- |
| 0 | 本次机器检查通过。默认模式仍可能有 partial |
| 1 | 语法诊断、失败、计数或产物不一致 |
| 2 | 参数或清单格式错误 |
| 3 | 严格模式下仍有 partial 或转换诊断 |

即使严格模式通过，也要独立核对文件和编译参数，并运行预先写好的语义断言。脚本不会给出语义准确率。仅有历史清单时可用 `--manifest-only` 汇总，不能当作产物验收。若只有汇总报告，不要传给脚本，引用原报告的统计范围。

`failed` 先读错误。对 `syntax_errors` 检查解析器输入。对 `partial_conversion` 查 `conversionDiagnostics` 与树内的 `_meta.clangBackend.unsupported`。即便状态是 `syntax_errors` 也可能同时有转换诊断。相同头文件在多个单元展开会重复计数。

清单脚本只核对计数、状态与产物。给语义问题归类时，按[三类原因怎样区分](project-feedback.md#三类原因怎样区分)回到具体表达式。检查下标写回时，可查 `clang-uast.ts` 的 `indexAccessor` 与 `clangIndexedReference`。检查模板名字时对照 Clang 的未决节点与 UAST 的 `clangLookup`。检查虚调用时区分声明和调用点，查看接收对象及 `clangExactVirtual`。单个字段的有无不能独立证明根因。

## 一个可复用的判断例子

对默认参数 `int f(int x = choose());`，对照 `f()` 与 `f(7)`。只查调用者函数体中的相应实参，不把声明中的默认表达式也算进来。前者应有一次 `choose()`，后者应保留显式的 7 且没有该调用。若只有省略标记，先追到准确的形参声明，不能据同名函数推断重载目标。
