"""Additional C/C++ language-model checks beyond the published four-build matrix."""

import argparse
from pathlib import Path
import os
import subprocess
import tempfile
from assess import read_reference
from astcheck import LLVM
from family import Bank, dump, ORIGINAL, BASE
from build import grouped, run_suite, build_run, Target


def profiles():
    yield "engine-clang", str(LLVM / "clang"), str(LLVM / "clang++"), "2", ()
    for cc, cxx in (("clang", "clang++"), ("gcc", "g++")):
        yield (
            cc + "-signed",
            cc,
            cxx,
            "1",
            ("-fsigned-char", "-fno-elide-constructors", "-D_GLIBCXX_ASSERTIONS"),
        )
        yield (
            cc + "-unsigned",
            cc,
            cxx,
            "3",
            ("-funsigned-char", "-fshort-enums", "-fno-elide-constructors"),
        )
        yield (
            cc + "-debug-library",
            cc,
            cxx,
            "0",
            ("-D_GLIBCXX_DEBUG", "-D_GLIBCXX_ASSERTIONS"),
        )


def jump_probe(bank, observations, work):
    """Isolate the warning under GCC -O1. Never change the frozen suite."""
    original = ORIGINAL / "cases/accuracy/path/nonlocal.c"
    content = original.read_text(encoding="utf8")
    sig = "int jump_branch_a(int x, int k)"
    if content.count(sig) != 1:
        raise ValueError("jump probe changed")
    variant = work / "volatile.c"
    variant.write_text(
        content.replace(sig, sig.replace("int k", "volatile int k")), encoding="utf8"
    )
    names = {
        k: k.replace(".", "_")
        for k in bank.truth()
        if k.startswith("jump_")
        and bank.entries[k.split(".")[0]]["item"] == "accuracy/path/nonlocal"
    }
    if len(names) != 8:
        raise ValueError("unexpected jump test scope")
    checks = []
    for src in (original, variant):
        for o in ("0", "1", "2", "3", "s"):
            result = subprocess.run(
                [
                    "gcc",
                    "-Wall",
                    "-Wextra",
                    "-Werror",
                    "-std=c11",
                    "-pedantic",
                    "-O" + o,
                    "-c",
                    src,
                    "-o",
                    work / "jump.o",
                ],
                capture_output=True,
                text=True,
                env={**os.environ, "LC_ALL": "C"},
                timeout=30,
            )
            warning = bool(result.returncode)
            if warning and (
                src != original
                or "[-Werror=clobbered]" not in result.stderr
                or result.stderr.count("error:") != 1
                or "jump_branch_a" not in result.stderr
            ):
                raise RuntimeError(result.stderr)
            flags = ("-Wno-error=clobbered",) if warning else ()
            values = build_run(
                Target(BASE, src.parent, [src], names), "gcc", "g++", o, 1, flags
            )
            if any(observations[k] != v for k, v in values.items()):
                raise ValueError("jump reference mismatch")
            checks.append(
                dict(
                    variant=src.stem,
                    opt="-O" + o,
                    strict_ok=not warning,
                    warning="-Wclobbered" if warning else None,
                    recheck=list(flags),
                    verified_judgments=len(names),
                )
            )
    return checks


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--jobs", type=int, default=4)
    args = p.parse_args()
    b = Bank.load()
    observations = read_reference(args.reference, b)
    report = dict(
        dataset_sha256=b.dataset,
        scope="Additional language configurations on the same host",
        runs={},
    )
    with tempfile.TemporaryDirectory(prefix="jump-probe-") as work:
        report["jump_probe"] = jump_probe(b, observations, Path(work))
    for name, cc, cxx, opt, flags in profiles():
        # The baseline and official audit still reject every warning. Only
        # this supplementary GCC profile permits the isolated warning.
        if name == "gcc-signed" and any(
            not p["strict_ok"] and p["opt"] == "-O1" for p in report["jump_probe"]
        ):
            flags = (*flags, "-Wno-error=clobbered")
        _, record = run_suite(
            b, grouped(b), cc, cxx, opt, args.jobs, observations, flags
        )
        report["runs"][name] = record
        print(name, record["judgments"], record["values_sha256"][:14], flush=True)
    dump(args.output, report)


if __name__ == "__main__":
    main()
