"""Parser contract checks kept outside the balanced return-value exercises."""

import argparse
import json
from pathlib import Path
import subprocess as sp
import tempfile
from astcheck import LLVM, environment, run, save, sha

EMPTY = "#if ENABLE_FEATURE\nint selected(void) {return 7;}\n#endif\n"
BODY = "int selected(void) {return 7;}\n"
HEADER = "#ifndef BASE_H\n#define BASE_H\nstruct Pair {int x; int y;};\n#endif\n"
SCENARIOS = {
    # name: source, options, non-blank after -E -P, expect selected()
    "blank": ("", [], False, False),
    "system_only": ("#include <stddef.h>\n", [], True, False),
    "system_disabled": (
        "#include <stdint.h>\n" + EMPTY,
        ["-DENABLE_FEATURE=0"],
        True,
        False,
    ),
    "system_active": (
        "#include <stdint.h>\n" + EMPTY,
        ["-DENABLE_FEATURE=1"],
        True,
        True,
    ),
    "pragma_only": ("#pragma STDC FP_CONTRACT OFF\n", [], True, False),
    "fp_on": (BODY, ["-ffp-contract=on"], True, True),
    "fp_fast": (BODY, ["-ffp-contract=fast"], True, True),
    "comments_multi": (BODY, ["-fcomment-block-commands=math,steps"], True, True),
    "comments": (
        "/* This unit intentionally contains no declarations. */\n",
        [],
        False,
        False,
    ),
    "macros": ("#define VALUE(x) ((x)+3)\n", [], False, False),
    "disabled": (EMPTY, ["-DENABLE_FEATURE=0"], False, False),
    "enabled": (EMPTY, ["-DENABLE_FEATURE=1"], True, True),
    "type": ("typedef struct Pair {int x; int y;} Pair;\n", [], True, False),
    "header_only": ('#include "base.h"\n#include "base.h"\n', [], True, False),
    "prototype": ("int helper(int x);\n", [], True, False),
    "ordinary": (BODY, [], True, True),
    "comment_option": (BODY, ["-fcomment-block-commands=threadsafety"], True, True),
    "fp_option": (BODY, ["-ffp-contract=off"], True, True),
}
EXTRAS = {
    "cpp": {
        "empty_namespace": ("namespace local {}\n", [], True, False),
        "constraint": ("static_assert(sizeof(int)>1);\n", [], True, False),
        "template": ("template<class T> struct Wrap {T data;};\n", [], True, False),
    },
    "c": {
        "constraint": ('_Static_assert(sizeof(int)>1,"int size");\n', [], True, False),
        "enum": ("enum Flags {LOW=1,HIGH=2};\n", [], True, False),
        "tag": ("struct Incomplete;\n", [], True, False),
    },
}


def trial(tmp, backend, *, engine=None, extended=False):
    cases = {}
    db = []
    source = tmp / "src"
    source.mkdir(exist_ok=True)
    (source / "base.h").write_text(HEADER)
    functions = {}
    for lang in ("c", "cpp"):
        cc = LLVM / ("clang" if lang == "c" else "clang++")
        std = "-std=c11" if lang == "c" else "-std=c++20"
        scenarios = {**SCENARIOS, **EXTRAS[lang]}
        if extended and lang == "cpp":
            # Keep the original 42 probes unchanged for historical comparisons.
            stack, control = "-fstack-clash-protection", "-fcf-protection=full"
            scenarios.update(
                stack_flag=(BODY, [stack], True, True),
                control_flag=(BODY, [control], True, True),
                combined_flags=(BODY, [stack, control], True, True),
            )
        for name, (code, flags, nonempty, selected) in scenarios.items():
            p = source / (name + "." + lang)
            p.write_text(code)
            args = [str(cc), std, *flags]
            expanded = sp.check_output([*args, "-E", "-P", p], timeout=20).strip()
            if bool(expanded) != nonempty:
                raise ValueError(f"Unexpected token count {p}")
            sp.run([*args, "-fsyntax-only", p], check=True, timeout=20)
            cases[p.name] = dict(
                flags=flags, bytes_nonblank=len(expanded), expected_selected=selected
            )
            db.append(
                dict(
                    file=str(p), directory=str(source), arguments=args + ["-c", str(p)]
                )
            )

    def inspect(path, tree, _):
        functions[path.name] = sum(
            node.get("type") == "FunctionDefinition"
            and node.get("id", {}).get("name") == "selected"
            for node in tree["body"]
        )

    results, _ = run(
        db,
        source,
        tmp,
        batch=len(db),
        backend=backend,
        inspect=inspect,
        **({"engine": engine} if engine else {}),
    )
    for r in results:
        name = Path(r["file"]).name
        case = cases[name]
        if extended:
            case["frontend"] = r["frontend"]
        case.update(
            status=r["status"],
            exported=r["root"],
            diagnostics=r["diagnostics"],
            syntax=r["syntax"],
            actual_selected=functions.get(name),
            error=r["error"],
            passed=bool(
                r["root"]
                and r["exit"] == 0
                and r["syntax"] == 0
                and functions.get(name) == int(case["expected_selected"])
            ),
        )
    return cases


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--strict", action="store_true")
    p.add_argument("--extended", action="store_true",
                   help="Also check auto fallback and three extra x86 Linux C++ flag combinations")
    args = p.parse_args()
    record = dict(
        scope="preprocessing and structural boundaries, independent of value judgments",
        spec_sha256=sha(
            json.dumps([HEADER, SCENARIOS, EXTRAS], sort_keys=True).encode()
        ),
        backends={},
    )
    if args.extended:
        record["base_spec_sha256"] = record.pop("spec_sha256")
    for backend in (("required", "auto", "off") if args.extended else ("required", "off")):
        with tempfile.TemporaryDirectory(prefix="family-probe-") as folder:
            results = trial(Path(folder), backend, extended=args.extended)
        failed = [k for k, v in results.items() if not v["passed"]]
        record["backends"][backend] = dict(
            environment=environment(LLVM / "clang", backend),
            total=len(results),
            failed=failed,
            cases=results,
        )
        print(backend, len(results), failed, flush=True)
    save(args.out, record)
    if args.strict and any(b["failed"] for b in record["backends"].values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
