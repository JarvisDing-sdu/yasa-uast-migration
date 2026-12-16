"""Compare alternate parser builds on the exact project build tree. No source rewriting."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
from astcheck import save, sha
from projects import measure, normalized, select_target, PROJECTS, PLAN


def snapshot(path):
    inputs = [
        path / "src/engine/parser/c-family/compiler-export-options.ts",
        path / "native/clang-extractor/selection.cpp",
        path / "native/clang-extractor/build/yasa-clang-extractor",
    ]
    return {str(p.relative_to(path)): sha(p.read_bytes()) for p in inputs}


def units(csv_file):
    result = {}
    with csv_file.open(encoding="utf8", newline="") as f:
        for r in csv.DictReader(f):
            if r["entry"] in result:
                raise ValueError("duplicate compile command")
            result[r["entry"]] = r
    return result


def compare(a, b):
    if not a or set(a) != set(b):
        raise ValueError("build entries changed")
    counts = Counter()
    for id_, before in a.items():
        after = b[id_]
        if before["file"] != after["file"]:
            raise ValueError("path changed")

        def good(r):
            return r["exit"] == "0" and r["root"] == "True" and r["syntax"] == "0"

        if not good(before):
            counts["recovered" if good(after) else "failed_both"] += 1
        elif not good(after):
            counts["regressed"] += 1
        elif before["status"] != after["status"] or json.loads(
            before["diagnostics"]
        ) != json.loads(after["diagnostics"]):
            counts["changed_diagnostics"] += 1
        else:
            counts["stable_status_and_counts"] += 1
    return dict(counts)


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("build", type=Path)
    a.add_argument("reference", type=Path)
    a.add_argument("engine", type=Path)
    a.add_argument("out", type=Path)
    a.add_argument("--projects", choices=list(PROJECTS), nargs="+")
    args = a.parse_args()
    base = json.loads((args.reference / "summary.json").read_text(encoding="utf8"))
    if sha(PLAN.read_bytes()) != base["plan_sha256"]:
        raise ValueError("project specifications changed")
    output = dict(
        scope="Status and diagnostic counts by compilation database entry",
        engine_files=snapshot(args.engine),
        plan_sha256=base["plan_sha256"],
        reference_sha256=sha((args.reference / "summary.json").read_bytes()),
        projects={},
    )
    args.out.mkdir(parents=True, exist_ok=False)
    total = Counter()
    for key in args.projects or base["projects"]:
        config = base["projects"][key]
        work = args.build.resolve()
        rows = select_target(key, work)
        if normalized(rows, work) != config["database_sha256"]:
            raise ValueError(f"different compile commands: {key}")
        data = measure(
            key,
            work,
            args.out,
            base["batch"],
            base["workers"],
            engine=args.engine.resolve(),
        )
        changes = compare(
            units(args.reference / (key + ".csv")), units(args.out / (key + ".csv"))
        )
        total.update(changes)
        output["projects"][key] = dict(comparison=changes, export=data)
        output["counts"] = dict(total)
        save(args.out / "comparison.json", output)
    print(total)
    if total["regressed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
