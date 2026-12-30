"""Check exact integral results separately from the paired, int-valued exercises."""

import argparse
from pathlib import Path
import subprocess as sp
import tempfile
from astcheck import LLVM, run, save, environment
from client_trees import walk
from family import digest

LIMITS = (7, 2**53 - 1, 2**53, 2**53 + 1, 2**53 + 2, 2**62 + 3, 2**63 - 1, 2**64 - 1)
DRIVER = '#include <stdio.h>\nunsigned long long selected(void);\nint main(void){ printf("%llu\\n",selected());return 0;}\n'


def inputs():
    for v in LIMITS:
        direct = "unsigned long long selected(void){ return " + str(v) + "ULL; }\n"
        yield "direct_" + str(v) + ".c", str(v), direct
        yield "direct_" + str(v) + ".cpp", str(v), direct
        yield (
            "argument_" + str(v) + ".cpp",
            str(v),
            (
                "template<unsigned long long V> struct Item {\n"
                "    static constexpr unsigned long long get(){ return V; }\n"
                "};\nunsigned long long selected(void){ return Item<"
                + str(v)
                + "ULL>::get(); }\n"
            ),
        )
        yield (
            "constant_" + str(v) + ".cpp",
            str(v),
            (
                "constexpr unsigned long long number(unsigned n){ while(n>1) --n; return "
                + str(v)
                + "ULL; }\n"
                "template<class T> constexpr unsigned long long code = number(sizeof(T));\n"
                "unsigned long long selected(void){ return code<int>; }\n"
            ),
        )


def perform(tmp):
    src = tmp / "src"
    src.mkdir()
    raw = {name: (value, code) for name, value, code in inputs()}
    db = []
    for name, (value, code) in raw.items():
        path = src / name
        path.write_text(code)
        cpp = path.suffix == ".cpp"
        standard = "-std=c++20" if cpp else "-std=c11"
        cc = LLVM / ("clang++" if cpp else "clang")
        driver = tmp / ("driver" + path.suffix)
        driver.write_text(DRIVER)
        for compiler in (cc, "g++" if cpp else "gcc"):
            exe = tmp / "check"
            sp.run(
                [
                    compiler,
                    standard,
                    "-O2",
                    "-pedantic",
                    "-Wall",
                    "-Wextra",
                    "-Werror",
                    path,
                    driver,
                    "-o",
                    exe,
                ],
                timeout=45,
                check=True,
            )
            if sp.check_output([exe], timeout=5, text=True) != value + "\n":
                raise ValueError("arithmetic disagreement on " + name)
        db.append(
            dict(
                file=str(path),
                directory=str(src),
                arguments=[str(cc), standard, "-c", str(path)],
            )
        )
    result = dict(
        scope="integer serialization and UAST literal fields only",
        expected={n: v for n, (v, _) in raw.items()},
        spec_sha256=digest([raw, DRIVER]),
        runtime_builds=2 * len(raw),
        environment=environment(LLVM / "clang", "required"),
        modes={},
    )
    for mode in ("required", "auto", "off"):
        found = {}

        def inspect(f, tree, _):
            defs = [
                t
                for t in tree["body"]
                if t.get("type") == "FunctionDefinition"
                and t.get("id", {}).get("name") == "selected"
            ]
            if len(defs) != 1:
                raise ValueError("missing selected definition " + f.name)
            if f.name.startswith("direct_"):
                literals = [
                    n for n in walk(defs[0]["body"]) if n.get("type") == "Literal"
                ]
                if len(literals) != 1:
                    raise ValueError("unexpected literal count")
                lit = literals[0]
                found[f.name] = dict(
                    form="text" if type(lit["value"]) is str else "number",
                    digits=str(lit["value"]),
                    exact=str(lit["value"]) == raw[f.name][0],
                )

        rows, _ = run(db, src, tmp, batch=32, workers=2, backend=mode, inspect=inspect)
        result["modes"][mode] = {}
        for r in rows:
            name = Path(r["file"]).name
            result["modes"][mode][name] = dict(
                frontend=r["frontend"],
                root=r["root"],
                status=r["status"],
                syntax=r["syntax"],
                reports=r["diagnostics"],
                error=(r["error"] or "").splitlines()[:1],
                literal=found.get(name),
            )
        print(
            mode,
            len(rows),
            sum(r["root"] for r in rows),
            "direct literals",
            sum(v["exact"] for v in found.values()),
            flush=True,
        )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    with tempfile.TemporaryDirectory(prefix="family-int-") as tmp:
        save(a.out, perform(Path(tmp)))
