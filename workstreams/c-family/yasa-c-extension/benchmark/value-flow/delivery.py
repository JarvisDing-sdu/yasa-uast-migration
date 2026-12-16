"""Two views of the same corpus: readable xAST-style cases and a neutral exam."""

import csv
import hashlib
import hmac
import json
import re
import secrets
from collections import defaultdict
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from catalog import (
    CASES,
    SUPPORT_FILES,
    SUPPORT_UNITS,
    VERSION,
    dump,
    expected,
    fingerprint,
    sha,
)
from runtime import compile_run, validate


def token(seed, key):
    code = hmac.new(seed.encode(), key.encode(), hashlib.sha256).hexdigest()
    return "vf_" + code[:20]


def decode(entries, keyfile):
    info = json.loads(keyfile.read_text(encoding="utf8"))
    if info["dataset_sha256"] != fingerprint() or info["version"] != VERSION:
        raise ValueError("exam belongs to a different dataset")
    ids = {token(info["seed"], key): key for key in expected(entries)}
    if len(ids) != 2 * len(entries):
        raise ValueError("duplicate exam ID")
    return ids


def review_names(pair):
    stem = "".join(s.capitalize() for s in pair.replace("@", "_mode_").split("_"))
    return {s: f"{stem}_{i:03d}_{s}.c" for i, s in enumerate("TF", 1)}


def metadata(row, unit, positive, path):
    names = review_names(row["pair"])
    return f"""// Introduction = {row["scene"]}
// Level = {row["level"]}
// Date = 2026-12-16
// T/F denotes return-value dependence within the specified input domain.
// evaluation information start
// real case = {str(positive).lower()}
// evaluation item = {unit.title}
// scene introduction = {row["scene"]}
// compose = {names["T"]} && !{names["F"]}
// bind_url = {path}
// evaluation information end
"""


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf8") as f:
        f.write(text)


def body(unit, pair, side, name, preamble):
    base, _, flag = pair.partition("@")
    old = base + "_" + side
    function = unit.functions[old][1].replace("int " + old + "(", "int " + name + "(", 1)
    lines = []
    if "USE_FIRST" in unit.context:
        lines.append("#define USE_FIRST " + (flag or "0"))
    if unit.context:
        lines.append(f'#include "{preamble}"')
    return "\n".join([*lines, function, ""])


def write_views(root, entries, units, seed):
    review = root / "review" / "sast-c" / "engine"
    exam = root / "exam"
    if root.exists() and any(root.iterdir()):
        raise ValueError(f"choose an empty export directory: {root}")
    root.mkdir(parents=True, exist_ok=True)
    dump(root / "key.json", dict(version=VERSION, dataset_sha256=fingerprint(), seed=seed))
    for base in (review, exam):
        for file in SUPPORT_FILES:
            write_text(base / "support" / file, (CASES / file).read_text(encoding="utf8"))
    groups = defaultdict(lambda: defaultdict(list))
    index = {}
    for item, unit in units.items():
        if unit.context:
            write_text(review / item / "context.h", unit.context + "\n")
            write_text(exam / "support" / (token(seed, item) + ".h"), unit.context + "\n")
    for pair, row in entries.items():
        item = row["item"]
        unit = units[item]
        names = review_names(pair)
        groups[item][row["level"]].append(
            {"compose": names["T"] + " && !" + names["F"], "scene": row["scene"]}
        )
        for side in "ab":
            key = f"{pair}.{side}"
            positive = row["positive"] == side
            label = "T" if positive else "F"
            rel = item + "/" + names[label]
            public = "vf_" + pair.replace("@", "_mode_") + "_" + side
            write_text(
                review / rel,
                metadata(row, unit, positive, rel) + body(unit, pair, side, public, "context.h"),
            )
            blind = token(seed, key)
            write_text(
                exam / "src" / (blind + ".c"),
                body(unit, pair, side, blind, token(seed, item) + ".h"),
            )
            index[key] = (rel, public, blind)

    for item, levels in groups.items():
        data = {
            "evaluation_item": units[item].title,
            "scene_levels": [
                dict(level=level, scene_list=levels[level]) for level in sorted(levels)
            ],
        }
        dump(review / item / "config.json", {item.split("/")[-1]: [data]})

    with (root / "review" / "index.csv").open("w", encoding="utf8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["id", "file", "function", "expected"])
        truth = expected(entries)
        for key, (file, name, _) in index.items():
            writer.writerow([key, file, name, "T" if truth[key] else "F"])
    ids = sorted(t[2] for t in index.values())
    write_text(exam / "predictions.csv", "id,prediction\n" + "".join(f"{i},\n" for i in ids))
    write_text(
        exam / "README.md",
        f"""# C11 函数返回值试题

共 {len(ids)} 项。每个 src/ 文件的文件名去掉扩展名即待判定函数名和试题编号。
函数接收两个 int 参数 x、k。x 取 0、1、2、3，k 取 0、1。
只要存在同一个 k，使某两个 x 的返回值不同，就填 T，否则填 F。
以标准 C11 分开编译各文件，头文件目录为 support，链接 support 下两个 .c 文件和数学库。
宏配置已写在需要它的文件里。程序入口由被测方提供。
在 predictions.csv 中填满 prediction 一列，保留编号，每项恰好一次。
请同时记录实现版本、运行环境、参数、失败项和时间。不得从参考答案生成提交。
""",
    )
    write_text(
        root / "review" / "README.md",
        """# C11 分项评审材料

打开 index.html 可离线对照源码、共享声明与每组输入返回值。index.csv 中的路径相对 sast-c/engine/。每个场景由一对文件共同评定。
T/F 指给定输入范围内返回值是否依赖 x。源码按 C11 翻译，头文件搜索路径是
sast-c/engine/support，链接同目录的 helper.c、bridge.c 和数学库。
这些文件借鉴 xAST 的层次和场景格式，分级仅供本地评审。
""",
    )
    return index


def check_configs(root, entries, units, index):
    """Read back actual config files and require one positive and one negative per scene."""
    review = root / "review" / "sast-c" / "engine"
    found = {str(p.parent.relative_to(review)) for p in review.rglob("config.json")}
    if found != set(units):
        raise ValueError("missing or extra config")
    truth = expected(entries)
    files = {t[0]: key for key, t in index.items()}
    referenced = set()
    for item, unit in units.items():
        path = review / item / "config.json"
        data = json.loads(path.read_text(encoding="utf8"))
        [group] = data[item.split("/")[-1]]
        if group["evaluation_item"] != unit.title:
            raise ValueError(f"wrong item: {item}")
        for level in group["scene_levels"]:
            for scene in level["scene_list"]:
                pair_ids = []
                match = re.fullmatch(r"(\w+_T\.c) && !(\w+_F\.c)", scene["compose"])
                if not match:
                    raise ValueError(f"invalid compose: {scene}")
                for positive, name in zip((True, False), match.groups()):
                    rel = item + "/" + name
                    key = files[rel]
                    pair = key.split(".")[0]
                    row = entries[pair]
                    pair_ids.append(pair)
                    if (
                        rel in referenced
                        or truth[key] != positive
                        or row["scene"] != scene["scene"]
                        or row["level"] != level["level"]
                        or row["item"] != item
                        or not (review / rel)
                        .read_text(encoding="utf8")
                        .startswith(metadata(row, unit, positive, rel))
                    ):
                        raise ValueError(f"wrong metadata: {rel}")
                    referenced.add(rel)
                if pair_ids[0] != pair_ids[1]:
                    raise ValueError(f"crossed pair: {pair_ids}")
    if referenced != set(files) or len(referenced) != len(truth):
        raise ValueError("unreferenced or missing files")
    if set(decode(entries, root / "key.json").items()) != {(v[2], k) for k, v in index.items()}:
        raise ValueError("anonymous ID mapping mismatch")


def check_binaries(root, entries, index, reference, compiler="clang"):
    """Compile each emitted .c as its own translation unit, then link the entire view."""
    for base, blind in ((root / "review" / "sast-c" / "engine", False), (root / "exam", True)):
        functions = {}
        sources = []
        for key, (rel, symbol, anon) in index.items():
            functions[key] = anon if blind else symbol
            sources.append(base / "src" / (anon + ".c") if blind else base / rel)
        sources.extend(base / "support" / f for f in SUPPORT_UNITS)
        if set(sources) != set(base.rglob("*.c")):
            raise ValueError(f"unexpected translation unit in {base}")
        data = compile_run(compiler, "0", sources, base / "support", functions)
        validate(entries, data, reference)


def archive(folder):
    # Neutral file ordering and fixed timestamps avoid encoding pair order in ZIP metadata.
    with ZipFile(folder.with_suffix(".zip"), "x") as bundle:
        for f in sorted(folder.rglob("*")):
            if f.is_file():
                info = ZipInfo(f.relative_to(folder.parent).as_posix(), (2026, 12, 16, 0, 0, 0))
                info.external_attr = 0o100644 << 16
                bundle.writestr(info, f.read_bytes(), compress_type=ZIP_DEFLATED)


def export(root, entries, units, seed=None, compilers=None):
    from runtime import observe

    index = write_views(root, entries, units, seed or secrets.token_hex(32))
    check_configs(root, entries, units, index)
    reference = None
    for compiler in compilers or ("clang", "gcc"):
        raw = observe(entries, compiler, "0")
        validate(entries, raw, reference)
        reference = raw
        check_binaries(root, entries, index, reference, compiler)
    write_text(root / "review" / "index.html", review_html(entries, units, reference))
    for view in ("exam", "review"):
        archive(root / view)
    checksums = "".join(
        f"{sha(p.read_bytes())}  {p.relative_to(root)}\n"
        for p in sorted(root.rglob("*"))
        if p.is_file()
    )
    write_text(root / "SHA256SUMS", checksums)


def review_html(entries, units, values):
    from catalog import ROOT

    items = {}
    for name, unit in units.items():
        context = unit.context
        for file in SUPPORT_FILES:
            if (file in context) or (
                file in SUPPORT_UNITS and '#include "shared.h"' in unit.context
            ):
                context += "\n\n// " + file + "\n" + (CASES / file).read_text(encoding="utf8")
        items[name] = dict(title=unit.title, context=context)

    rows = []
    for pair, row in entries.items():
        base, _, flag = pair.partition("@")
        samples = []
        for side in "ab":
            key = pair + "." + side
            _, code = units[row["item"]].functions[base + "_" + side]
            samples.append(
                dict(
                    key=key,
                    code=code,
                    label="T" if row["positive"] == side else "F",
                    values=values[key],
                )
            )
        rows.append(dict(row, flag=flag, samples=samples))
    data = dict(version=VERSION, digest=fingerprint(), rows=rows, items=items)
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    return (ROOT / "review.template.html").read_text(encoding="utf8").replace("__CORPUS__", payload)
