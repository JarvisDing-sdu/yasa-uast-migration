"""Run the actual case functions. No labels, pair IDs or scores go into a binary."""

import concurrent.futures
from dataclasses import dataclass
from pathlib import Path
import subprocess as sp
import tempfile
import time
from family import (
    BASE,
    ORIGINAL,
    CPP,
    LANG,
    RULES,
    SHARED,
    SUFFIX,
    catalog,
    runtime,
    digest,
    label_from_grid,
    path_for,
    support,
    symbol,
)


@dataclass
class Target:
    cohort: str
    include: Path
    sources: list
    names: dict
    flags: tuple = ()
    isolated: bool = False


def grouped(bank):
    for cohort, rows in bank.index().items():
        sources = sorted({path_for(r) for r in rows.values()})
        sources.extend(
            p for p in support(cohort).values() if p.suffix in (".c", ".cpp")
        )
        for flag in ("0", "1") if cohort == BASE else ("",):
            names = {
                k: symbol(k)
                for k in catalog.expected(rows)
                if k.split(".")[0].partition("@")[2] in ("", flag)
            }
            flags = ("-DUSE_FIRST=" + flag,) if flag else ()
            yield Target(
                cohort,
                catalog.CASES if cohort == BASE else SHARED,
                sources,
                names,
                flags,
            )


def build_run(target, cc, cxx, opt, jobs, extra=()):
    if not target.names or len(set(target.names.values())) != len(target.names):
        raise ValueError("missing or repeated function under one build configuration")
    if (
        not target.sources
        or len(set(target.sources)) != len(target.sources)
        or jobs < 1
    ):
        raise ValueError("source list or compile concurrency invalid")
    with tempfile.TemporaryDirectory(prefix="family-run-") as tmp:
        work = Path(tmp)
        driver = work / ("driver" + SUFFIX[LANG[target.cohort]])
        driver.write_text(runtime.driver_text(target.names.values()), encoding="utf8")

        def compile_one(i_source):
            i, src = i_source
            cpp = src.suffix == ".cpp"
            if src.suffix not in (".cpp", ".c"):
                raise ValueError(f"invalid compilation unit: {src}")
            binary = cxx if cpp else cc
            standard = RULES["standards"]["cpp" if cpp else "c"]
            flags = [
                "-std=" + standard,
                "-O" + opt,
                "-pedantic",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-pthread",
                "-I",
                target.include,
                *target.flags,
            ]
            # In a split paper a helper used only by a sibling is intentionally unused.
            if target.isolated:
                flags.append("-Wno-unused-function")
            flags.extend(
                arg
                for arg in extra
                if (cpp or arg != "-fno-elide-constructors")
                and (
                    arg != "-Wno-error=clobbered"
                    or src == ORIGINAL / "cases/accuracy/path/nonlocal.c"
                )
            )
            obj = work / f"q{i}.o"
            proc = sp.run(
                [binary, *flags, "-c", src, "-o", obj],
                capture_output=True,
                text=True,
                timeout=180,
            )
            if proc.returncode:
                raise RuntimeError(f"{src} {binary} failed:\n{proc.stderr[:2200]}")
            return obj

        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
            objects = list(pool.map(compile_one, enumerate([*target.sources, driver])))
        exe = work / "values"
        link = cxx if target.cohort == CPP else cc
        sp.run([link, *objects, "-pthread", "-lm", "-o", exe], check=True, timeout=120)
        output = sp.check_output([exe], cwd=work, text=True, timeout=45)
        return runtime.parse_result(list(target.names), output)


def verify(bank, observed, reference=None):
    runtime.validate(bank.entries, observed, reference)
    truth = bank.truth()
    for key, v in observed.items():
        if label_from_grid(v) != truth[key]:
            raise ValueError(f"pairwise oracle mismatch: {key}")
    return digest(observed)


def run_suite(bank, targets, cc, cxx, opt, jobs, reference=None, extra=()):
    start = time.monotonic()
    total = {}
    records = []
    for target in targets:
        values = build_run(target, cc, cxx, opt, jobs, extra)
        for key, v in values.items():
            if key in total and (
                total[key] != v or target.cohort != BASE or "@" in key
            ):
                raise ValueError(f"changed or duplicate observation {key}")
            total[key] = v
        records.append(
            dict(
                cohort=target.cohort,
                flags=list(target.flags),
                units=len(target.sources),
                symbols=len(values),
                evaluations=len(values) * len(catalog.DOMAIN) * 3,
            )
        )
    checksum = verify(bank, total, reference)
    versions = [
        sp.check_output([exe, "--version"], text=True).splitlines()[0]
        for exe in (cc, cxx)
    ]
    return total, dict(
        compilers=versions,
        optimization="-O" + opt,
        extra=list(extra),
        builds=records,
        judgments=len(total),
        values_sha256=checksum,
        elapsed_s=round(time.monotonic() - start, 3),
    )
