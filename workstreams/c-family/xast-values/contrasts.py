"""Compare successively richer, location-independent projections of UAST bodies.

No simulation and no detector. Even matching shapes with different values are
common. Equal projections are leads for manual review, not proof of lost code.
"""

import argparse
from collections import Counter
import csv
from pathlib import Path
import re
import tempfile

from astcheck import run, save, LLVM, totals, environment
from check_trees import structures, roster, grouped_db
from family import ROOT, Bank, digest, symbol
from shipping import exam_db, decode

OMIT = {"loc", "_meta", "range", "comments", "parent"}
SCALARS = {"name", "value", "operator", "prefix", "computed", "literalType"}
GROUPS = ("shape", "operands", "typed", "same_projection")


def stable_string(v):
    if not isinstance(v, str):
        return v
    if v.startswith("__yasa_"):
        v = re.sub(r"_\d+(_\d+)?$", "_#", v)
    elif "(lambda at " in v or "(anonymous " in v or "(unnamed " in v:
        v = re.sub(r"\bat [^)]*:\d+:\d+", "at <position>", v)
    return v


def project(node, typed=False):
    if isinstance(node, list):
        return [project(n, typed) for n in node]
    if not isinstance(node, dict):
        return stable_string(node)
    result = {}
    for k, v in node.items():
        if k in OMIT:
            continue
        if isinstance(v, (dict, list)):
            result[k] = project(v, typed)
        elif k == "type" or k in SCALARS:
            result[k] = v if k == "value" else stable_string(v)
    if typed:
        meta = node.get("_meta") or {}
        raw = meta.get("clang") or {}
        extra = {k: stable_string(raw[k]) for k in ("kind", "type") if raw.get(k)}
        if isinstance(meta.get("clangType"), str):
            extra["clangType"] = stable_string(meta["clangType"])
        if extra:
            result["_type_hint"] = extra
    return result


def record(node):
    body = node["body"]
    return {
        "shape": digest(structures(body)),
        "operands": digest(project(body)),
        "typed": digest(project(body, True)),
    }


def distinction(a, b):
    for key in GROUPS[:-1]:
        if a[key] != b[key]:
            return key
    return GROUPS[-1]


def summarize(b, rows):
    if rows.keys() != b.truth().keys():
        raise ValueError("missing questions")
    labels = {p: distinction(rows[p + ".a"], rows[p + ".b"]) for p in b.entries}
    return {
        lang: dict(
            Counter(v for p, v in labels.items() if b.entries[p]["language"] == lang)
        )
        for lang in ("c", "cpp")
    }, labels


def collect(b, dest, backend, exam=None, debug=None):
    if exam:
        db, source, requirements, _ = exam_db(b, exam, LLVM)
        names = decode(b, exam.parent / "key.json")
    else:
        requirements = roster(b)
        db = grouped_db(requirements)
        source = ROOT.parent
        names = {symbol(key): key for key in b.truth() if "@" not in key}
    out = {}

    def inspect(f, tree, r):
        definitions = {
            n.get("id", {}).get("name"): n
            for n in tree["body"]
            if n.get("type") == "FunctionDefinition"
        }
        mode = None
        if not exam and "config_a" in requirements[f]:
            choices = [
                definitions["config_" + s]["body"]["body"][-1]["argument"]["name"]
                for s in "ab"
            ]
            mode = {("x", "k"): 1, ("k", "x"): 0}[tuple(choices)]
        for fn in requirements[f]:
            node = definitions[fn]
            key = (
                (f"config@{mode}." + fn[-1])
                if mode is not None and fn in ("config_a", "config_b")
                else names[fn]
            )
            projection = record(node)
            if key in out and (mode is None or out[key] != projection):
                raise ValueError("unanticipated duplicate: " + key)
            out[key] = projection
            if debug:
                save(debug / (key + ".json"), node["body"])

    if debug:
        debug.mkdir(exist_ok=False, parents=True)
    with tempfile.TemporaryDirectory(prefix="vf-bodies-") as work:
        results, _ = run(
            db,
            source,
            Path(work),
            batch=32,
            workers=3,
            backend=backend,
            inspect=inspect,
        )
    if any(not r["root"] or r["exit"] or r["syntax"] != 0 for r in results):
        raise ValueError("Incomplete UAST")
    stats, labels = summarize(b, out)
    dest.mkdir(exist_ok=False, parents=True)
    with (dest / "projections.csv").open("x", newline="", encoding="utf8") as stream:
        w = csv.writer(stream, lineterminator="\n")
        w.writerow(["id", *GROUPS[:-1]])
        for k, r in sorted(out.items()):
            w.writerow([k, *r.values()])
    info = dict(
        scope="UAST body projections only",
        dataset_sha256=b.dataset,
        edition="anonymous" if exam else "grouped",
        environment=environment(LLVM / "clang", backend),
        units=totals(results),
        counts=stats,
        judgments=len(out),
        projection_sha256=digest(out),
        unresolved=[k for k, v in labels.items() if v == "same_projection"],
    )
    save(dest / "summary.json", info)
    print(backend, info["edition"], stats, info["unresolved"][:10], flush=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("out", type=Path)
    a.add_argument("--exam", type=Path)
    a.add_argument("--backend", choices=["off", "required"], default="required")
    a.add_argument(
        "--debug", type=Path, help="scratch directory for local inspection only"
    )
    args = a.parse_args()
    b = Bank.load()
    b.check()
    collect(b, args.out, args.backend, args.exam, args.debug)
