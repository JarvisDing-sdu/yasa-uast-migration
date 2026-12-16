"""Coverage, locations, function signatures and coarse tree structure, not taint scores."""

from collections import defaultdict
import argparse
import csv
from pathlib import Path
import tempfile

from astcheck import LLVM, environment, run, save, totals
from family import Bank, RULES, ROOT, SHARED, catalog, digest, path_for, support, symbol


def roster(bank):
    units = defaultdict(set)
    for row in bank.entries.values():
        src = path_for(row)
        for side in "ab":
            units[src].add(symbol(row["pair"] + "." + side))
    for cohort in bank.index():
        for name, p in support(cohort).items():
            if name.endswith((".c", ".cpp")):
                units[p] = set()
    return dict(units)


def grouped_db(requirements):
    db = []
    for f in sorted(requirements):
        include = catalog.CASES if f.is_relative_to(catalog.CASES) else SHARED
        flags = ["0", "1"] if "USE_FIRST" in f.read_text(encoding="utf8") else [""]
        lang = f.suffix[1:]
        for flag in flags:
            args = [
                str(LLVM / ("clang++" if lang == "cpp" else "clang")),
                "-std=" + RULES["standards"][lang],
                "-I",
                str(include),
            ]
            if flag:
                args.append("-DUSE_FIRST=" + flag)
            db.append(
                dict(
                    file=str(f),
                    directory=str(f.parent),
                    arguments=[*args, "-c", str(f)],
                )
            )
    return db


def structures(root):
    # Exclude location and Clang metadata. A histogram alone is not an
    # equivalence proof, so retain the node sequence including field edges.
    edges = []
    stack = [("$", root)]
    while stack:
        label, node = stack.pop()
        if isinstance(node, list):
            for i, child in reversed(list(enumerate(node))):
                stack.append((str(i), child))
        elif isinstance(node, dict):
            kind = node.get("type")
            if isinstance(kind, str):
                edges.append((label, kind))
            for field in sorted(node, reverse=True):
                if field not in (
                    "_meta",
                    "loc",
                    "range",
                    "comments",
                    "parent",
                ) and isinstance(node[field], (list, dict)):
                    stack.append((field, node[field]))
    return edges


def check_functions(requirements, describe):
    found = []
    issues = []
    observed = set()
    choices = []

    def inspect(f, tree, record):
        public = describe[f]
        expected = requirements[f]
        if not expected:
            return
        lines = f.read_text(encoding="utf8").splitlines()
        definitions = defaultdict(list)
        for node in tree["body"]:
            if node.get("type") == "FunctionDefinition":
                definitions[node.get("id", {}).get("name")].append(node)
        branch = {}
        for fn in sorted(expected):
            if len(definitions[fn]) != 1:
                issues.append(f"{public}, {fn}: {len(definitions[fn])} definitions")
                continue
            node = definitions[fn][0]
            observed.add(fn)
            info = node.get("_meta", {}).get("originalLocation", {})
            line = info.get("start", {}).get("line", 0)
            good_location = (
                info.get("physicalFile") == str(f)
                and 0 < line <= len(lines)
                and lines[line - 1].startswith("int " + fn + "(")
            )
            good_args = [
                p.get("id", {}).get("name") for p in node.get("parameters", [])
            ] == ["x", "k"]
            edges = structures(node.get("body"))
            good_return = any(kind == "ReturnStatement" for _, kind in edges)
            found.append(
                dict(
                    file=public,
                    fn=fn,
                    location=good_location,
                    args=good_args,
                    returns=good_return,
                    nodes=len(edges),
                    shape_sha256=digest(edges),
                )
            )
            if not (good_location and good_args and good_return):
                issues.append(
                    f"{public} {fn} location={good_location}, args={good_args}, return={good_return}"
                )
            if fn in ("config_a", "config_b"):
                statements = node.get("body", {}).get("body", [])
                branch[fn] = (
                    statements[-1].get("argument", {}).get("name")
                    if statements
                    else None
                )
        if branch:
            choices.append([branch.get("config_a"), branch.get("config_b")])

    return inspect, found, observed, issues, choices


def check(bank, backend, dest, batch=24, workers=3, exam=None):
    if exam is None:
        requirements = roster(bank)
        rows = grouped_db(requirements)
        source = ROOT.parent
        describe = {path: str(path.relative_to(source)) for path in requirements}
    else:
        from shipping import exam_db

        rows, source, requirements, describe = exam_db(bank, exam, LLVM)
    dest.mkdir(exist_ok=False, parents=True)
    with tempfile.TemporaryDirectory(prefix="vf-struct-") as tmp:
        work = Path(tmp)
        inspect, found, observed, issues, choices = check_functions(
            requirements, describe
        )
        results, elapsed = run(
            rows,
            source,
            work,
            batch=batch,
            workers=workers,
            backend=backend,
            inspect=inspect,
        )
    for rec in results:
        rec["file"] = describe[Path(rec["file"])]
    if exam is None and sorted(choices, key=str) != [["k", "x"], ["x", "k"]]:
        issues.append("Did not observe both macro configurations")
    wanted = set().union(*requirements.values())
    missed = sorted(wanted - observed)
    expected_checks = sum(len(requirements[Path(row["file"])]) for row in rows)
    if expected_checks != len(found):
        issues.append("One or more definitions missing")
    report = dict(
        scope="structural evidence",
        view="anonymous" if exam else "grouped",
        environment=environment(LLVM / "clang", backend),
        rules=RULES["version"],
        dataset_sha256=bank.dataset,
        batch=batch,
        workers=workers,
        dump_seconds=elapsed,
        **totals(results),
        required_symbols=len(wanted),
        observed_symbols=len(observed),
        checks=len(found),
        expected_checks=expected_checks,
        good_checks=sum(f["location"] and f["args"] and f["returns"] for f in found),
        skipped_symbols=missed,
        issues=issues,
        macro_returns=choices,
        by_language={
            suffix: totals([r for r in results if r["file"].endswith("." + suffix)])
            for suffix in ("c", "cpp")
        },
    )
    save(dest / "summary.json", report)
    save(
        dest / "diagnostics.json",
        [
            {k: v for k, v in r.items() if k != "entry"}
            for r in results
            if r["diagnostics"] or r["syntax"] or r["exit"]
        ],
    )
    with (dest / "functions.csv").open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "file",
                "fn",
                "location",
                "args",
                "returns",
                "nodes",
                "shape_sha256",
            ],
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(
            sorted(found, key=lambda r: (r["file"], r["fn"], r["shape_sha256"]))
        )
    print(
        backend,
        report["units"],
        report["roots"],
        report["partial_units"],
        report["syntax"],
        report["good_checks"],
        report["issues"][:2],
        flush=True,
    )
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--backend", choices=["required", "off", "auto"], default="required")
    p.add_argument("--exam", type=Path)
    p.add_argument(
        "--strict", action="store_true", help="also fail for any partial conversions"
    )
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--batch", type=int, default=24)
    args = p.parse_args()
    b = Bank.load()
    b.check()
    r = check(b, args.backend, args.out, args.batch, args.workers, args.exam)
    if (
        r["issues"]
        or r["units"] != r["roots"]
        or r["syntax"]
        or r["missing_syntax_counts"]
        or (args.strict and r["partial_units"])
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
