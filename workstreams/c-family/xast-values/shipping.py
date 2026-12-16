"""Produce a labelled reviewer edition and a blinded exam from a single roster."""

from collections import defaultdict
import hashlib
import hmac
import json
import re
import secrets
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from build import Target, run_suite
from family import (
    VERSION,
    SUFFIX,
    RULES,
    dump,
    group_rows,
    sha,
    support,
    symbol,
    catalog,
    digest,
)


def token(seed, key):
    if not re.fullmatch(r"[0-9a-f]{64}", seed):
        raise ValueError("expected a 256-bit exam seed")
    return (
        "vf_"
        + hmac.new(bytes.fromhex(seed), key.encode(), hashlib.sha256).hexdigest()[:24]
    )


def identities(bank, seed):
    result = {token(seed, k): k for k in bank.truth()}
    if len(result) != len(bank.truth()):
        raise ValueError("duplicate exam ID")
    return result


def decode(bank, keyfile):
    data = json.loads(keyfile.read_text(encoding="utf8"))
    if (
        data["version"] != VERSION
        or data["dataset_sha256"] != bank.dataset
        or data.get("protocol_sha256") != bank.check()["protocol_sha256"]
    ):
        raise ValueError("wrong edition or version for the key")
    mapping = identities(bank, data["seed"])
    if digest(sorted(mapping)) != data["id_sha256"]:
        raise ValueError("exam ID checksum mismatch")
    return mapping


def write(path, text):
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("x", encoding="utf8", newline="") as f:
        f.write(text)


def langdir(lang):
    return "sast-" + lang + "/engine"


def names_for(pair, row):
    stem = "".join(part.capitalize() for part in pair.replace("@", "_mode_").split("_"))
    return {
        s: f"{stem}_{n:03d}_{s}" + SUFFIX[row["language"]]
        for n, s in enumerate(("T", "F"), 1)
    }


def question(unit, pair, side, fn, header):
    old = symbol(pair + "." + side)
    body = unit.functions[old][1]
    parts = []
    if "USE_FIRST" in unit.context:
        parts.append("#define USE_FIRST " + (pair.partition("@")[2] or "0"))
    if unit.context:
        parts.append('#include "' + header + '"')
    parts.append(body.replace("int " + old + "(", "int " + fn + "(", 1))
    return "\n".join(parts) + "\n"


def marker(row, unit, label, files, rel):
    return f"""// Introduction = {row["scene"]}
// Level = {row["level"]}
// T/F denotes finite-domain return-value dependence.
// evaluation information start
// real case = {str(label == "T").lower()}
// evaluation item = {unit.title}
// scene introduction = {row["scene"]}
// compose = {files["T"]} && !{files["F"]}
// bind_url = {rel}
// evaluation information end
"""


def texts(bank, seed):
    exam = {}
    review = {}
    refs = {}
    configs = defaultdict(lambda: defaultdict(list))
    for cohort, rows in bank.index().items():
        lang = next(iter(rows.values()))["language"]
        for filename, path in support(cohort).items():
            src = path.read_text(encoding="utf8")
            exam["support/" + filename] = src
            review[langdir(lang) + "/support/" + filename] = src
    for item, rows in group_rows(bank.entries, "item").items():
        lang = next(iter(rows.values()))["language"]
        unit = bank.units[item]
        prefix = langdir(lang) + "/" + item + "/"
        ext = ".hpp" if lang == "cpp" else ".h"
        ctx = token(seed, "preamble:" + item) + ext
        if unit.context:
            exam["support/" + ctx] = unit.context + "\n"
            review[prefix + "context" + ext] = unit.context + "\n"
        for pair, row in rows.items():
            files = names_for(pair, row)
            configs[item][row["level"]].append(
                dict(scene=row["scene"], compose=files["T"] + " && !" + files["F"])
            )
            for side in "ab":
                key = pair + "." + side
                label = "T" if row["positive"] == side else "F"
                rel = prefix + files[label]
                public = "vf_" + pair.replace("@", "_mode_") + "_" + side
                blind = token(seed, key)
                path = "src/" + blind + SUFFIX[lang]
                if path in exam or rel in review:
                    raise ValueError(f"colliding export names at {key}")
                exam[path] = question(unit, pair, side, blind, ctx)
                review[rel] = marker(row, unit, label, files, rel) + question(
                    unit, pair, side, public, "context" + ext
                )
                refs[key] = dict(
                    lang=lang,
                    cohort=row["cohort"],
                    exam=(path, blind),
                    review=(rel, public),
                )
        data = dict(
            evaluation_item=unit.title,
            scene_levels=[
                dict(level=level, scene_list=cases)
                for level, cases in sorted(configs[item].items())
            ],
        )
        review[prefix + "config.json"] = (
            json.dumps({item.split("/")[-1]: [data]}, ensure_ascii=False, indent=2)
            + "\n"
        )
    names = sorted(v["exam"][1] for v in refs.values())
    exam["predictions.csv"] = "id,prediction\n" + "".join(i + ",\n" for i in names)
    exam["README.md"] = f"""# C 和 C++ 返回值判定

本卷 {VERSION} 有 {len(names)} 道独立题。每份 src/ 源文件的文件名去掉扩展名，就是要判定的函数名与编号。
函数为 int f(int x, int k)，结果只考虑下列输入。固定 k 等于 0 或 1，让 x 依次取 0、1、2、3。
只要在同一个 k 下有两个返回值不同，填 T。每个 k 各自返回常数时填 F。
把所有编号和判断写入 predictions.csv 的两列，不留空行或缺项。不可把分析失败记作 F。
如事先约好只测一种语言，只提交 src/ 内对应 .c 或 .cpp 后缀的全部编号。

C 编译标准为 C11，C++ 为 C++20。头文件路径为 support/。每个题文件独立编译。
辅助文件 helper.c、bridge.c、c_api.c 按 C11 编译。bridge.cpp 按 C++20 编译。
C++ 题需要 C 接口时同时链接 c_api.c 的对象。Linux 链接数学库和线程库。
所有函数只使用题内约定的小整数输入，其他输入不在评测范围内。
"""
    review["README.md"] = (
        "# C 与 C++ 评审材料\n\nT/F 表示给定八个输入下的返回值依赖。每个场景两题都正确才算通过。config.json 沿用 xAST 的题目组织字段。用配套 Python 程序评分。每种语言编译时包含各自 engine/support 目录。\n"
    )
    truth = bank.truth()
    review["index.csv"] = "id,language,file,function,expected\n" + "".join(
        f"{key},{v['lang']},{v['review'][0]},{v['review'][1]},{'T' if truth[key] else 'F'}\n"
        for key, v in sorted(refs.items())
    )
    return exam, review, refs


def file_hashes(root):
    return {
        p.relative_to(root).as_posix(): sha(p.read_bytes())
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def build_targets(bank, folder, view, refs):
    for cohort, rows in bank.index().items():
        lang = next(iter(rows.values()))["language"]
        include = (
            folder / "support" if view == "exam" else folder / langdir(lang) / "support"
        )
        targets = {k: refs[k][view] for k in catalog.expected(rows)}
        sources = [folder / rel for rel, _ in targets.values()]
        sources.extend(
            include / n for n in support(cohort) if n.endswith((".c", ".cpp"))
        )
        yield Target(
            cohort,
            include,
            sources,
            {k: f for k, (_, f) in targets.items()},
            isolated=True,
        )


def validate_view(bank, folder, view, refs):
    info = set()
    for target in build_targets(bank, folder, view, refs):
        for src in target.sources:
            info.add(src)
    if info != {p for p in folder.rglob("*") if p.suffix in (".cpp", ".c")}:
        raise ValueError("orphaned compilation unit in " + view)
    return len(info)


def write_views(bank, folder, seed):
    folder.mkdir(parents=True, exist_ok=False)
    exam, review, refs = texts(bank, seed)
    meta = dict(
        version=VERSION,
        dataset_sha256=bank.dataset,
        protocol_sha256=bank.check()["protocol_sha256"],
        seed=seed,
        id_sha256=digest(sorted(identities(bank, seed))),
    )
    for view, files in (("exam", exam), ("review", review)):
        for name in sorted(files):
            write(folder / view / name, files[name])
        validate_view(bank, folder / view, view, refs)
        meta[view + "_sha256"] = digest(file_hashes(folder / view))
    dump(folder / "key.json", meta)
    return refs


def check_view(bank, src, view):
    if view not in ("exam", "review"):
        raise ValueError("unknown edition")
    key = src.parent / "key.json"
    decode(bank, key)
    info = json.loads(key.read_text(encoding="utf8"))
    exam, review, refs = texts(bank, info["seed"])
    expected = {
        n: sha(s.encode()) for n, s in (exam if view == "exam" else review).items()
    }
    if digest(expected) != info[view + "_sha256"] or expected != file_hashes(src):
        raise ValueError(f"{view} sources or index differ from release")
    validate_view(bank, src, view, refs)
    return refs


def exam_db(bank, exam, llvm):
    src = exam.resolve()
    refs = check_view(bank, src, "exam")
    include = src / "support"
    required = {src / v["exam"][0]: {v["exam"][1]} for v in refs.values()}
    for cohort in bank.index():
        for name in support(cohort):
            if name.endswith((".cpp", ".c")):
                required[include / name] = set()
    db = []
    for path in sorted(required):
        ext = path.suffix[1:]
        compiler = llvm / ("clang++" if ext == "cpp" else "clang")
        db.append(
            dict(
                directory=str(src),
                file=str(path),
                arguments=[
                    str(compiler),
                    "-std=" + RULES["standards"][ext],
                    "-I",
                    str(include),
                    "-c",
                    str(path),
                ],
            )
        )
    return db, src, required, {p: str(p.relative_to(src)) for p in required}


def bundle(src, destination):
    with ZipFile(destination, "x") as z:
        for p in sorted(src.rglob("*")):
            if not p.is_file():
                continue
            entry = ZipInfo(
                p.relative_to(src).as_posix(), date_time=(2026, 12, 16, 0, 0, 0)
            )
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, p.read_bytes(), compress_type=ZIP_DEFLATED)
    with ZipFile(destination) as z:
        if z.testzip() is not None or {
            i: sha(z.read(i)) for i in z.namelist()
        } != file_hashes(src):
            raise ValueError("archive verification failed")


def export(bank, folder, jobs, reference):
    seed = secrets.token_hex(32)
    write_views(bank, folder, seed)
    records = []
    for view in ("exam", "review"):
        src = folder / view
        refs = check_view(bank, src, view)
        for cc, cxx in RULES["audit"]["compilers"]:
            _, result = run_suite(
                bank,
                build_targets(bank, src, view, refs),
                cc,
                cxx,
                "0",
                jobs,
                reference,
            )
            records.append(dict(view=view, **result))
            print(view, cc, result["judgments"], result["values_sha256"], flush=True)
        bundle(src, folder / (view + ".zip"))
    dump(
        folder / "verification.json",
        dict(
            version=VERSION,
            dataset_sha256=bank.dataset,
            protocol_sha256=bank.check()["protocol_sha256"],
            exam_sha256=sha((folder / "exam.zip").read_bytes()),
            review_sha256=sha((folder / "review.zip").read_bytes()),
            runs=records,
        ),
    )
    write(
        folder / "SHA256SUMS",
        "".join(
            sha((folder / file).read_bytes()) + "  " + file + "\n"
            for file in ["exam.zip", "review.zip", "key.json", "verification.json"]
        ),
    )
