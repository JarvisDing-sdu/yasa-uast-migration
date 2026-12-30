"""Rebuild pinned public libraries and measure only front-end export coverage."""

import argparse
import csv
import json
from pathlib import Path
import shlex
import subprocess as sp
import tarfile
import tempfile
from astcheck import ENGINE, ROOT, LLVM, environment, run, save, sha, space, totals

PLAN = ROOT / "real/projects.json"
PROJECTS = json.loads(PLAN.read_text(encoding="utf8"))


def urls(folder, selected):
    for key in selected:
        info = PROJECTS[key]
        ref = info["ref"]
        if len(ref) != 40:
            ref = "refs/tags/" + ref
        url = f"https://codeload.github.com/{info['repo']}/tar.gz/{ref}"
        print(
            shlex.join(
                [
                    "curl",
                    "-qfsSL",
                    "--max-time",
                    "120",
                    "--max-filesize",
                    "40000000",
                    url,
                    "-o",
                    str(folder / (key + ".tar.gz")),
                ]
            )
        )


def prepare(key, archives, work):
    data = PROJECTS[key]
    space(work)
    archive = archives / (key + ".tar.gz")
    if sha(archive.read_bytes()) != data["sha256"]:
        raise ValueError(f"Wrong source archive for {key}")
    src = work / "src" / key
    build = work / "build" / key
    if src.exists() or build.exists():
        raise FileExistsError(f"Use a fresh working tree: {key}")
    src.parent.mkdir(exist_ok=True)
    with tarfile.open(archive, "r:gz") as tar:
        names = {Path(m.name).parts[0] for m in tar.getmembers()}
        if len(names) != 1:
            raise ValueError(f"Not a single project archive: {key}")
        tar.extractall(src.parent, filter="data")
    (src.parent / names.pop()).rename(src)
    args = [
        "cmake",
        "-S",
        src / data.get("cmake_root", ""),
        "-B",
        build,
        "-G",
        "Ninja",
        "-DCMAKE_C_COMPILER=" + str(LLVM / "clang"),
        "-DCMAKE_CXX_COMPILER=" + str(LLVM / "clang++"),
        "-DCMAKE_EXPORT_COMPILE_COMMANDS=ON",
        "-DCMAKE_BUILD_TYPE=Release",
        "-DCMAKE_POLICY_VERSION_MINIMUM=3.10",
        "-DBUILD_SHARED_LIBS=OFF",
        "-DBUILD_TESTING=OFF",
        "-DFETCHCONTENT_FULLY_DISCONNECTED=ON",
        *["-D" + f for f in data["configure"]],
    ]
    sp.run(args, check=True, timeout=240)


def build_target(key, work, jobs):
    target = PROJECTS[key]["target"]
    folder = work / "build" / key
    sp.run(["ninja", "-C", folder, f"-j{jobs}", target], check=True, timeout=1800)


def select_target(key, work):
    # Include dependencies such as the 8-, 12- and 16-bit versions of JPEG
    # compilation units. A filename alone does not identify a compiler job.
    target = PROJECTS[key]["target"]
    folder = work / "build" / key
    deps = json.loads(
        sp.check_output(["ninja", "-C", folder, "-t", "compdb-targets", target])
    )
    outputs = {str((folder / r["output"]).resolve()) for r in deps}
    cdb = json.loads((folder / "compile_commands.json").read_text(encoding="utf8"))
    rows = []
    for row in cdb:
        if str((Path(row["directory"]) / row["output"]).resolve()) not in outputs:
            continue
        if not any(
            Path(row["file"]).resolve().is_relative_to(path.resolve())
            for path in (work / "src" / key, folder)
        ):
            raise ValueError(
                f"Unexpected source outside target for {key}: {row['file']}"
            )
        row["arguments"] = shlex.split(row.pop("command"))
        rows.append(row)
    if not rows or len(rows) != len({r["output"] for r in rows}):
        raise ValueError(f"No unique object outputs selected in {key}")
    produced = {
        str((folder / r["output"]).resolve())
        for r in deps
        if r["output"].endswith((".o", ".obj"))
    }
    matched = {str((Path(row["directory"]) / row["output"]).resolve()) for row in rows}
    if produced != matched:
        raise ValueError(f"Incomplete target {key}: {sorted(produced ^ matched)[:4]}")
    return rows


def normalized(rows, work):
    data = (
        json.dumps(rows, sort_keys=True, ensure_ascii=False)
        .replace(str(work), "<work>")
        .replace(str(LLVM), "<llvm>")
    )
    return sha(data.encode())


def language_rows(rows):
    """An assembler object is required for linking but is outside the C/C++ parser scope."""
    assembly = [r for r in rows if Path(r["file"]).suffix in (".S", ".s", ".asm")]
    return [r for r in rows if r not in assembly], assembly


def matches_database(key, work, record):
    raw = select_target(key, work)
    selected, assembly = language_rows(raw)
    mixed = record.get("other_languages")
    return (
        normalized(selected, work) == record["database_sha256"]
        and bool(assembly) == bool(mixed)
        and (
            not assembly
            or (
                mixed["target_objects"] == len(raw)
                and mixed["full_database_sha256"] == normalized(raw, work)
            )
        )
    )


def measure(key, work, dest, batch, workers, engine=ENGINE, *, backend="required"):
    full = select_target(key, work)
    rows, assembly = language_rows(full)
    source = work / "src" / key
    generated = [
        Path(r["file"]) for r in rows if not Path(r["file"]).is_relative_to(source)
    ]
    # Generated units are part of the target too. Keep the compilation database
    # intact and use the common build and source ancestor for extraction.
    result, elapsed = run(
        rows,
        work if generated else source,
        work,
        batch=batch,
        workers=workers,
        engine=engine,
        backend=backend,
    )

    def relative(f):
        return (
            str(f.relative_to(source))
            if f.is_relative_to(source)
            else "@build/" + str(f.relative_to(work / "build" / key))
        )

    for r in result:
        r["file"] = relative(Path(r["file"]))
    out = totals(result)
    out.update(
        target=PROJECTS[key]["target"],
        database_sha256=normalized(rows, work),
        dump_seconds=elapsed,
    )
    if generated:
        out["generated"] = [relative(p) for p in generated]
    if assembly:
        out["other_languages"] = dict(
            target_objects=len(full),
            assembly_files=[
                str(Path(r["file"]).relative_to(work / "src" / key)) for r in assembly
            ],
            full_database_sha256=normalized(full, work),
        )
    save(dest / (key + ".json"), out)
    with (dest / (key + ".csv")).open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(result[0]), lineterminator="\n")
        writer.writeheader()
        for r in result:
            writer.writerow(
                {
                    **r,
                    "diagnostics": json.dumps(
                        r["diagnostics"], sort_keys=True, separators=(",", ":")
                    ),
                }
            )
    print(
        key,
        out["units"],
        out["roots"],
        out["syntax"],
        out["partial_units"],
        out["conversion_reports"],
        elapsed,
        flush=True,
    )
    return out


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("archives", type=Path)
    a.add_argument(
        "--urls",
        action="store_true",
        help="Print download commands without running them",
    )
    a.add_argument(
        "--projects", nargs="+", choices=list(PROJECTS), default=list(PROJECTS)
    )
    a.add_argument("--out", type=Path)
    a.add_argument(
        "--work",
        type=Path,
        help="Optional empty build directory to retain for API checks",
    )
    a.add_argument("--jobs", type=int, default=5)
    a.add_argument("--workers", type=int, default=3)
    a.add_argument("--batch", type=int, default=32)
    a.add_argument(
        "--native-extractor", choices=("required", "auto"), default="required",
        help="Native extractor policy for the benchmark. The original baseline uses required.",
    )
    args = a.parse_args()
    if args.urls:
        urls(args.archives, args.projects)
        return
    if (
        args.out is None
        or min(args.jobs, args.workers, args.batch) < 1
        or len(set(args.projects)) != len(args.projects)
    ):
        a.error("choose a fresh output, distinct projects and positive limits")
    dest = args.out.resolve()
    dest.mkdir(parents=True, exist_ok=False)
    summary = dict(
        scope="compile and UAST export only",
        environment=environment(LLVM / "clang", args.native_extractor),
        batch=args.batch,
        workers=args.workers,
        plan_sha256=sha(PLAN.read_bytes()),
        projects={},
    )
    with tempfile.TemporaryDirectory(prefix="family-build-") as tmp:
        parent = Path(tmp) if args.work is None else args.work.resolve()
        if args.work:
            parent.mkdir(parents=True, exist_ok=False)
        for key in args.projects:
            with tempfile.TemporaryDirectory(dir=parent) as area:
                work = parent if args.work else Path(area)
                prepare(key, args.archives.resolve(), work)
                build_target(key, work, args.jobs)
                summary["projects"][key] = measure(
                    key, work, dest, args.batch, args.workers, backend=args.native_extractor
                )
                save(dest / "summary.json", summary)


if __name__ == "__main__":
    main()
