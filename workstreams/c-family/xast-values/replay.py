"""Build a control and a candidate in private scratch copies of the same engine.

For the recorded Linux x86_64 toolchain only. The development headers must
already be available. Does not install, switch, or patch the checked-out Engine.
"""

from pathlib import Path
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import shutil
import subprocess as sp
import sys
import tempfile

from astcheck import ROOT, ENGINE, LLVM, BINARY, save, sha, snapshot, space
from boundaries import trial
from compare_exports import snapshot as fingerprints

EXPERIMENT = ROOT / "evidence/experiment"
PATCH = ROOT / "experiments/frontend.patch"
NATIVE = Path("native/clang-extractor")


def duplicate(dest, patch):
    dest.mkdir(parents=True, exist_ok=False)
    for folder in ("src", "deps", "resource", "native"):
        shutil.copytree(
            ENGINE / folder,
            dest / folder,
            ignore=shutil.ignore_patterns("build", "__pycache__")
            if folder == "native"
            else None,
        )
    for f in ["package.json", "tsconfig.json"]:
        shutil.copyfile(ENGINE / f, dest / f)
    (dest / "node_modules").symlink_to(
        ENGINE / "node_modules", target_is_directory=True
    )
    if patch:
        sp.run(
            ["patch", "--batch", "--fuzz=0", "-p1", "-i", PATCH],
            cwd=dest,
            check=True,
            timeout=30,
        )


def build(dest, headers):
    toolchain = LLVM.parent
    native = dest / NATIVE
    out = native / "build"
    out.mkdir(exist_ok=False)
    cc = LLVM / "clang++"
    driver = LLVM / "clang"
    triple = sp.check_output([driver, "-dumpmachine"], text=True).strip()
    resource = sp.check_output([driver, "-print-resource-dir"], text=True).strip()
    if triple != "x86_64-pc-linux-gnu":
        raise RuntimeError("This reproducer uses Linux x86_64 binaries")
    flags = [
        cc,
        "-O3",
        "-DNDEBUG",
        f'-DYASA_DEFAULT_TARGET="{triple}"',
        f'-DYASA_DRIVER_REALPATH="{driver}"',
        f'-DYASA_RESOURCE_DIR="{resource}"',
        "-isystem",
        headers,
    ]
    names = ["main.cpp", "metadata.cpp", "selection.cpp"]

    def compile_one(src):
        obj = out / (src + ".o")
        sp.run([*flags, "-c", native / src, "-o", obj], check=True, timeout=300)
        return obj

    with ThreadPoolExecutor(max_workers=3) as pool:
        objects = list(pool.map(compile_one, names))
    lib = toolchain / "lib"
    exe = out / BINARY.name
    sp.run(
        [
            cc,
            "-O3",
            "-DNDEBUG",
            *objects,
            "-o",
            exe,
            "-Wl,--disable-new-dtags,-rpath," + str(lib),
            lib / "libclang-cpp.so.23.1",
            lib / "libLLVM.so.23.1",
        ],
        check=True,
        timeout=60,
    )
    if sp.check_output([exe, "--capabilities"]) != sp.check_output(
        [BINARY, "--capabilities"]
    ):
        raise ValueError("Different tool contract")
    sp.run(
        [sys.executable, "-B", native / "test-metadata.py", exe, driver],
        cwd=dest,
        timeout=120,
        check=True,
    )
    sp.run(
        ["node", "node_modules/typescript/bin/tsc", "-p", "tsconfig.json", "--noEmit"],
        check=True,
        cwd=dest,
        timeout=240,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("headers", type=Path, help="LLVM and Clang 23 include root")
    p.add_argument("out", type=Path)
    p.add_argument(
        "--build", type=Path, help="Reuse the 16 selected targets from projects.py"
    )
    p.add_argument("--reference", type=Path, default=ROOT / "evidence/projects")
    p.add_argument("--projects", nargs="+")
    args = p.parse_args()
    header = args.headers.resolve()
    for h in ("clang/AST/ASTContext.h", "llvm/Support/JSON.h"):
        if not (header / h).is_file():
            p.error(h + " was not found")
    options = json.loads((EXPERIMENT / "build.json").read_bytes())
    if sha(PATCH.read_bytes()) != options["patch_sha256"]:
        raise ValueError("patch version changed")
    current = snapshot(ENGINE)
    ref = json.loads((args.reference / "summary.json").read_bytes())
    if ref["environment"]["engine"]["source_sha256"] != current["source_sha256"]:
        raise ValueError("Use a fresh reference for this engine")
    if args.projects and not args.build:
        p.error("select a build directory with --projects")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    report = dict(engine=current, patch_sha256=options["patch_sha256"], variants={})
    with tempfile.TemporaryDirectory(prefix="frontends-") as tmp:
        for tag in ["control", "candidate"]:
            space(Path(tmp))
            dest = Path(tmp) / tag / "engine"
            duplicate(dest, tag == "candidate")
            build(dest, header)
            summary = dict(engine_files=fingerprints(dest), probes={})
            for backend in ["required", "off"]:
                with tempfile.TemporaryDirectory(dir=tmp) as test:
                    checks = trial(Path(test), backend, engine=dest)
                summary["probes"][backend] = checks
                print(
                    tag,
                    backend,
                    sum(r["passed"] for r in checks.values()),
                    "/",
                    len(checks),
                    flush=True,
                )
            report["variants"][tag] = summary
            save(out / "probes.json", report)
            if args.build:
                cmd = [
                    sys.executable,
                    "-B",
                    ROOT / "compare_exports.py",
                    args.build,
                    args.reference,
                    dest,
                    out / tag,
                ]
                if args.projects:
                    cmd += ["--projects", *args.projects]
                sp.run(cmd, check=True)
    if current != snapshot(ENGINE):
        raise RuntimeError("Engine state changed during the run")
    if not all(
        t["passed"]
        for ps in report["variants"]["candidate"]["probes"].values()
        for t in ps.values()
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
