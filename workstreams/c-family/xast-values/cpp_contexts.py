"""Paired C++20 declaration and lifetime probes. They are outside the graded set."""

from pathlib import Path
import argparse
import subprocess as sp
import tempfile
from concurrent.futures import ThreadPoolExecutor
from itertools import product

from astcheck import LLVM, run, save, totals, environment
from family import digest, catalog

DRIVER = """#include <cstdio>
int observe(int,int);
int main(){
    for(int k=0;k<2;k++) for(int x=0;x<4;x++)
        std::printf("%d\\n",observe(x,k));
}
"""
# Every pair changes one aspect of a translation unit. All programs are
# independently linked, so identically named specializations never collide.


def specs():
    for where, inside, external in product(
        ("project", "system"), (False, True), (False, True)
    ):
        key = f"{where}_{'inline' if inside else 'outline'}_{'extern' if external else 'simple'}"
        member = (
            "int read() const { return value+N; }" if inside else "int read() const;"
        )
        decl = "extern template struct Bucket<3>;\n" if external else ""
        header = f"""#pragma once
template<int N> struct Bucket {{
    int value;
    {member}
}};
{decl}"""
        method = (
            ""
            if inside
            else "template<int N> int Bucket<N>::read() const { return value+N; }\n"
        )
        source = f"""#include <bucket.hpp>
{method}template struct Bucket<3>;
int observe(int x,int k) {{
    return Bucket<3>{{x}}.read()+k;
}}
"""
        yield (
            key,
            dict(
                group="explicit_instantiation",
                header=header,
                mode=where,
                code=source,
                expected=[x + k + 3 for x, k in catalog.DOMAIN],
            ),
        )
    for factory, lifetime in product((False, True), (False, True)):
        key = f"lifetime_{'factory' if factory else 'braces'}_{'destructor' if lifetime else 'trivial'}"
        end = "~Token() {}" if lifetime else ""
        fn = "Token create() { return Token{9}; }\n" if factory else ""
        expr = "=create()" if factory else "{9}"
        source = f"""struct Token {{ int n; {end} }};
{fn}struct Row {{ int value; Token marker{expr}; }};
int observe(int x,int k) {{
    Row row{{x}};
    return row.value+row.marker.n+k;
}}
"""
        yield (
            key,
            dict(
                group="aggregate_default",
                header="",
                mode=None,
                code=source,
                expected=[x + k + 9 for x, k in catalog.DOMAIN],
            ),
        )


def build(cases, work):
    db = []
    for name, case in cases.items():
        area = work / name
        area.mkdir()
        flags = ["-std=c++20"]
        if case["header"]:
            folder = area / "inc"
            folder.mkdir()
            (folder / "bucket.hpp").write_text(case["header"])
            flags += ["-I" if case["mode"] == "project" else "-isystem", str(folder)]
        src = area / (name + ".cpp")
        src.write_text(case["code"])
        db.append(
            dict(
                file=str(src),
                directory=str(area),
                arguments=[str(LLVM / "clang++"), *flags, "-c", str(src)],
            )
        )
    return db


def evaluate(row, cc, opt):
    src = Path(row["file"])
    exe = src.with_suffix("." + cc + opt)
    driver = src.parents[1] / "driver.cpp"
    sp.run(
        [
            cc,
            *row["arguments"][1:-2],
            "-Werror",
            "-Wextra",
            "-Wall",
            "-pedantic",
            "-O" + opt,
            str(src),
            driver,
            "-o",
            str(exe),
        ],
        check=True,
        timeout=90,
    )
    result = sp.check_output([exe], text=True, timeout=20)
    return list(map(int, result.splitlines()))


def run_check(path, jobs, cases=None):
    if cases is None:
        cases = dict(specs())
    report = dict(
        scope="C++20 context variations; no score",
        spec_sha256=digest(cases),
        cases=cases,
        backends={},
        runtime={},
    )
    with tempfile.TemporaryDirectory(prefix="cpp-contexts-") as folder:
        root = Path(folder)
        (root / "driver.cpp").write_text(DRIVER)
        rows = build(cases, root)
        for cc, opt in product(("clang++", "g++"), ("0", "2")):
            with ThreadPoolExecutor(max_workers=jobs) as pool:
                grid = {
                    Path(row["file"]).stem: r
                    for row, r in zip(
                        rows, pool.map(lambda a: evaluate(a, cc, opt), rows)
                    )
                }
            if grid != {key: r["expected"] for key, r in cases.items()}:
                raise ValueError("unexpected context probe results")
            report["runtime"][cc + " -O" + opt] = dict(
                compiler=sp.check_output([cc, "--version"], text=True).splitlines()[0],
                vectors_sha256=digest(grid),
            )
        for backend in ("required", "off"):

            def inspect(f, tree, record):
                defns = [
                    n
                    for n in tree["body"]
                    if n.get("type") == "FunctionDefinition"
                    and n.get("id", {}).get("name") == "observe"
                ]
                if len(defns) != 1:
                    raise ValueError("missing observation: " + f.stem)

            results, _ = run(
                rows,
                root,
                root,
                batch=len(rows),
                workers=2,
                backend=backend,
                inspect=inspect,
            )
            summary = totals(results)
            if (
                summary["roots"] != len(cases)
                or summary["syntax"]
                or summary["missing_syntax_counts"]
                or summary["failures"]
            ):
                raise ValueError("incomplete probe results")
            conversions = {Path(r["file"]).stem: r["diagnostics"] for r in results}
            report["backends"][backend] = dict(
                environment=environment(LLVM / "clang", backend),
                summary=summary,
                conversions=conversions,
            )
            print(
                backend,
                summary["roots"],
                summary["partial_units"],
                summary["reasons"],
                flush=True,
            )
    save(path, report)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("output", type=Path)
    a.add_argument("--jobs", type=int, default=4)
    args = a.parse_args()
    run_check(args.output, args.jobs)
