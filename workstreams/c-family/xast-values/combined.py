"""Use ONE separately built copy for both plans. Keep overlapping unit tables once."""

import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess as sp
import tempfile

from astcheck import ENGINE, save, sha, snapshot
from boundaries import trial
from check_flags import PATCH as FLAGS
from compare_exports import compare, snapshot as fingerprints, units
import heldout
import projects
from replay import build, duplicate, PATCH
from verify_evidence import E, ensure, hashed, verify_table


def inputs(prefix, key):
    if prefix == "heldout":
        return [
            E / "heldout" / "flags" / (key + ".csv"),
            E / "heldout" / (key + ".csv"),
        ]
    return [
        E / "experiment/candidate" / (key + ".csv"),
        E / "projects" / (key + ".csv"),
    ]


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("headers", type=Path)
    a.add_argument("build", type=Path)
    a.add_argument("extra", type=Path)
    a.add_argument("out", type=Path)
    a.add_argument(
        "--rocksdb-build", type=Path, help="Only for separate build directories"
    )
    a.add_argument(
        "--evidence",
        type=Path,
        default=E,
        help="Root containing projects/summary.json and heldout/summary.json",
    )
    args = a.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    metadata = dict(
        scope="two independent plans tested on one isolated frontend",
        engine=snapshot(ENGINE),
        patches={p.name: sha(p.read_bytes()) for p in (PATCH, FLAGS)},
        plans={},
    )
    with tempfile.TemporaryDirectory(prefix="family-combined-") as tmp:
        dest = Path(tmp) / "engine"
        duplicate(dest, True)
        sp.run(
            ["patch", "--batch", "--fuzz=0", "-p1", "-i", FLAGS],
            cwd=dest,
            check=True,
            timeout=30,
        )
        build(dest, args.headers.resolve())
        metadata["engine_files"] = fingerprints(dest)
        metadata["probes"] = {}
        for backend in ("required", "off"):
            with tempfile.TemporaryDirectory(dir=tmp) as test:
                results = trial(Path(test), backend, engine=dest)
            ensure(all(r["passed"] for r in results.values()), "boundary case failed")
            metadata["probes"][backend] = len(results)
        counts = Counter()
        for prefix, plan, builddir in [
            ("projects", projects.PLAN, args.build),
            ("heldout", heldout.PLAN, args.extra),
        ]:
            ref = args.evidence / prefix
            base = json.loads((ref / "summary.json").read_bytes())
            projects.PLAN = plan
            projects.PROJECTS = json.loads(plan.read_bytes())
            ensure(
                base["plan_sha256"] == hashed(plan)
                and metadata["engine"]["source_sha256"]
                == base["environment"]["engine"]["source_sha256"],
                "changed plan or engine",
            )
            ensure(
                set(projects.PROJECTS) == set(base["projects"]), "incomplete baseline"
            )
            group = dict(
                plan_sha256=hashed(plan),
                reference_sha256=hashed(ref / "summary.json"),
                projects={},
            )
            metadata["plans"][prefix] = group
            for key, entry in base["projects"].items():
                work = (
                    args.rocksdb_build
                    if key == "rocksdb" and args.rocksdb_build
                    else builddir
                ).resolve()
                ensure(
                    projects.matches_database(key, work, entry), "changed build " + key
                )
                with tempfile.TemporaryDirectory(dir=tmp) as scratch:
                    place = Path(scratch)
                    result = projects.measure(
                        key, work, place, base["batch"], base["workers"], engine=dest
                    )
                    unitfile = place / (key + ".csv")
                    records = units(unitfile)
                    verify_table(
                        records, json.loads((place / (key + ".json")).read_bytes())
                    )
                    delta = compare(units(ref / unitfile.name), records)
                    counts.update(delta)
                    digest = hashed(unitfile)
                    # Retain only genuinely new per-unit evidence in the release.
                    shared = next(
                        (
                            p
                            for p in inputs(prefix, key)
                            if p.exists() and hashed(p) == digest
                        ),
                        None,
                    )
                    if shared is None:
                        (out / unitfile.name).write_bytes(unitfile.read_bytes())
                    group["projects"][key] = dict(
                        comparison=delta, export=result, unit_sha256=digest
                    )
                    metadata["counts"] = dict(counts)
                    save(out / "summary.json", metadata)
        print(dict(counts), flush=True)
        if counts["regressed"]:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
