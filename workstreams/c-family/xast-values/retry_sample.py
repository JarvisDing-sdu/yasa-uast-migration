"""Retest the same selected files with the public default native mode.
The sample is stratified by the forced mode result, not a project estimate.
"""

import argparse
from collections import defaultdict
import json
from pathlib import Path
from astcheck import ENGINE, LLVM, environment, run, save, sha, snapshot
from compare_exports import units
from heldout import PLAN
import projects


def stratum(r):
    return r["error"].splitlines()[0] if r["error"] else r["status"]


def choose(rows, count):
    if count < 1:
        raise ValueError("sample size must be positive")
    groups = defaultdict(list)
    for r in rows.values():
        groups[stratum(r)].append(r["file"])
    if not groups or any(len(set(v)) != len(v) for v in groups.values()):
        raise ValueError("need unique filenames in each stratum")
    return {k: sorted(v)[:count] for k, v in sorted(groups.items())}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("build", "reference", "out"):
        p.add_argument(arg, type=Path)
    p.add_argument("--per-group", type=int, default=1)
    a = p.parse_args()
    work = a.build.resolve()
    projects.PLAN = PLAN
    projects.PROJECTS = json.loads(PLAN.read_bytes())
    ref = json.loads((a.reference / "summary.json").read_bytes())
    if (
        ref["plan_sha256"] != sha(PLAN.read_bytes())
        or ref["environment"]["engine"]["source_sha256"]
        != snapshot(ENGINE)["source_sha256"]
        or not projects.matches_database("rocksdb", work, ref["projects"]["rocksdb"])
    ):
        raise ValueError("different target or engine")
    baseline = units(a.reference / "rocksdb.csv")
    selection = choose(baseline, a.per_group)
    commands = projects.select_target("rocksdb", work)
    index = {}
    for row in commands:
        path = Path(row["file"])
        src = work / "src/rocksdb"
        name = (
            str(path.relative_to(src))
            if path.is_relative_to(src)
            else "@build/" + str(path.relative_to(work / "build/rocksdb"))
        )
        if name in index:
            raise ValueError("ambiguous filename")
        index[name] = row
    report = dict(
        scope="first names in each forced-native outcome, sorted within group",
        per_group=a.per_group,
        selection=selection,
        environment=environment(LLVM / "clang", "auto"),
        database_sha256=ref["projects"]["rocksdb"]["database_sha256"],
        results={},
    )
    if a.out.exists():
        raise FileExistsError(a.out)
    for status, group in selection.items():
        for name in group:
            rows, elapsed = run(
                [index[name]], work, work, batch=1, workers=1, backend="auto"
            )
            row = rows[0]
            row["file"] = name
            report["results"][name] = dict(
                baseline=status, dump_seconds=elapsed, unit=row
            )
            save(a.out, report)
            print(name, status, row["frontend"], row["status"], elapsed, flush=True)


if __name__ == "__main__":
    main()
