"""Compile unmodified items under neighbouring language standards.

Never reduce the published C11/C++20 denominator. This report lists every item
that did not build with full warnings, and verifies the values of the rest.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import re
import subprocess as sp
import tempfile
from assess import read_reference
from build import grouped
from family import Bank, LANG, ROOT, SUFFIX, digest, dump, path_for, runtime

STANDARDS = {"c": ["c99", "c17", "c23"], "cpp": ["c++14", "c++17", "c++23"]}
TOOLS = (("clang", "clang++"), ("gcc", "g++"))


def compiler_error(text):
    errors = [
        row.strip() for row in text.splitlines() if re.search(r"(?:fatal )?error:", row)
    ]
    if not errors:
        raise ValueError("Compiler failed without a diagnostic: " + text[:320])
    return (
        errors[0]
        .split("error:", 1)[1]
        .strip()
        .replace(str(ROOT.parent), "<suite>")[:260]
    )


def one_target(bank, target, cc, cxx, standard, pool):
    source_items = {
        path_for(row): row["item"]
        for row in bank.entries.values()
        if row["cohort"] == target.cohort
    }
    lang = LANG[target.cohort]

    def args(src):
        cpp = src.suffix == ".cpp"
        std = "c11" if not cpp and lang == "cpp" else standard
        return [
            cxx if cpp else cc,
            "-std=" + std,
            "-O0",
            "-pthread",
            "-pedantic",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-I",
            target.include,
            *target.flags,
        ]

    with tempfile.TemporaryDirectory(prefix="vf-standards-") as folder:
        d = Path(folder)

        def compile_one(row):
            index, src = row
            out = d / (str(index) + ".o")
            proc = sp.run(
                [*args(src), "-c", src, "-o", out],
                capture_output=True,
                text=True,
                env={**os.environ, "LC_ALL": "C"},
                timeout=120,
            )
            return out, src, compiler_error(proc.stderr) if proc.returncode else None

        valid = []
        reject = {}
        optional_support = {}
        for obj, src, error in pool.map(compile_one, enumerate(target.sources)):
            if error:
                if src not in source_items:
                    optional_support[src.name] = error
                    continue
                reject[source_items[src]] = error
            else:
                valid.append(obj)
        # C++14 does not have inline variables. Do not force the common C++
        # bridge on independent items when every bridge client was excluded.
        # Linking the remaining sources with no missing symbol remains mandatory.
        for support, reason in optional_support.items():
            if support != "bridge.cpp" or any(
                '#include "bridge.hpp"' in f.read_text(encoding="utf8")
                and item not in reject
                for f, item in source_items.items()
            ):
                raise RuntimeError("support file " + support + ": " + reason)
        keep = {
            k: fn
            for k, fn in target.names.items()
            if bank.entries[k.split(".")[0]]["item"] not in reject
        }
        if not keep:
            return reject, {}, optional_support
        driver = d / ("driver" + SUFFIX[lang])
        driver.write_text(runtime.driver_text(keep.values()))
        exe = d / "run"
        sp.run(
            [*args(driver), driver, *valid, "-lm", "-o", exe], check=True, timeout=120
        )
        output = sp.check_output([exe], cwd=d, text=True, timeout=60)
        return reject, runtime.parse_result(list(keep), output), optional_support


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("dest", type=Path)
    a.add_argument("--jobs", type=int, default=4)
    args = a.parse_args()
    b = Bank.load()
    ref = read_reference(ROOT / "evidence", b)
    report = dict(
        scope="Alternate standards with -O0 -Wall -Wextra -Werror -pedantic, same host and standard library. Not scored.",
        dataset_sha256=b.dataset,
        standards={},
    )
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for lang, standards in STANDARDS.items():
            wanted = {k for k, v in b.entries.items() if v["language"] == lang}
            items = {b.entries[k]["item"] for k in wanted}
            for std in standards:
                result = dict(language=lang, items=len(items), compilers={})
                shared = items.copy()
                for cc, cxx in TOOLS:
                    observed = {}
                    excluded = {}
                    unused_support = {}
                    for target in grouped(b):
                        if LANG[target.cohort] != lang:
                            continue
                        bad, values, support = one_target(b, target, cc, cxx, std, pool)
                        unused_support.update(support)
                        for key, reason in bad.items():
                            excluded.setdefault(key, reason)
                        for k, v in values.items():
                            if v != ref[k]:
                                raise ValueError(
                                    f"{std} changed value {k}, {v} != {ref[k]}"
                                )
                            observed[k] = v
                    keep = items - set(excluded)
                    expected = {
                        k + "." + s
                        for k in wanted
                        if b.entries[k]["item"] in keep
                        for s in "ab"
                    }
                    if expected != set(observed):
                        raise ValueError("item coverage inconsistent across flags")
                    shared &= keep
                    name = cxx if lang == "cpp" else cc
                    result["compilers"][name] = dict(
                        version=sp.check_output(
                            [name, "--version"], text=True
                        ).splitlines()[0],
                        excluded=excluded,
                        unused_support=unused_support,
                        verified_items=len(keep),
                        verified_judgments=len(observed),
                        values_sha256=digest(observed),
                    )
                    print(
                        std, name, len(keep), len(observed), len(excluded), flush=True
                    )
                result["common_items"] = sorted(shared)
                report["standards"][std] = result
                dump(args.dest, report)


if __name__ == "__main__":
    main()
