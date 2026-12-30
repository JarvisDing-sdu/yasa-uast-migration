"""Optional structural smoke test on this benchmark only. No dataflow predictions."""

import argparse
import json
import shutil
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

from bench import check_release
from catalog import CASES, ROOT, SUPPORT_UNITS, dump, fingerprint, read_catalog, sha
from delivery import decode, write_views

ENGINE = (ROOT / "../../../../../engine").resolve()


def git_info(repo):
    def git(*args):
        return subprocess.check_output(["git", "-C", repo, *args], text=True).strip()

    return dict(head=git("rev-parse", "HEAD"), dirty=bool(git("status", "--porcelain")))


def compilation_database(cc, files, source, include):
    rows = []
    for f in sorted(files):
        flags = (
            ("0", "1") if source == CASES and "USE_FIRST" in f.read_text(encoding="utf8") else ("",)
        )
        for flag in flags:
            args = [cc, "-std=c11", "-I", str(include)]
            if flag:
                args.append("-DUSE_FIRST=" + flag)
            rows.append(dict(directory=str(source), file=str(f), arguments=args + ["-c", str(f)]))
    return rows


def has_return(node):
    if isinstance(node, list):
        return any(has_return(item) for item in node)
    if not isinstance(node, dict):
        return False
    return node.get("type") == "ReturnStatement" or any(
        has_return(value) for key, value in node.items() if key not in ("_meta", "loc")
    )


def audit_manifest(trees, db, source, requirements, backend):
    manifest = json.loads((trees / "manifest.json").read_text(encoding="utf8"))
    results = manifest["results"]
    n = len(db)
    if (
        manifest["language"] != "c-cpp"
        or manifest["astBackend"] != "clang"
        or manifest["completed"] != n
        or manifest["total"] != n
        or len(results) != n
        or len({r["entryId"] for r in results}) != n
        or len({r.get("output") for r in results}) != n
        or Counter(r["sourceFile"] for r in results) != Counter(r["file"] for r in db)
    ):
        raise ValueError("manifest incomplete or target mismatch")

    issues = []
    partial = []
    status = Counter()
    frontends = Counter()
    syntax = 0
    checked = 0
    errors = Counter()
    seen = set()
    branches = []
    for result in results:
        f = Path(result["sourceFile"])
        rel = f.relative_to(source).as_posix()
        state = result["status"]
        if result["exitCode"] or state not in {"no_syntax_errors", "partial_conversion"}:
            raise ValueError(f"not a clean export: {rel}, {state}")
        tree = json.loads((trees / result["output"]).read_text(encoding="utf8"))
        if tree.get("type") != "CompileUnit":
            raise ValueError(f"unexpected UAST root {rel}")
        status[state] += 1
        frontends[result["frontend"]["actual"]] += 1
        syntax += result["diagnostics"]
        diagnostics = result["conversionDiagnostics"]
        if diagnostics:
            errors.update(diagnostics)
            partial.append(dict(file=rel, diagnostics=diagnostics))
        if bool(diagnostics) != (state == "partial_conversion"):
            issues.append(f"diagnostics/status mismatch: {rel}")
        definitions = {}
        for node in tree["body"]:
            if node.get("type") == "FunctionDefinition":
                name = node.get("id", {}).get("name")
                if name in requirements[f]:
                    if name in definitions:
                        issues.append(f"{rel}: duplicate {name}")
                    definitions[name] = node
        code = f.read_text(encoding="utf8").splitlines()
        branch = {}
        for name in sorted(requirements[f]):
            checked += 1
            seen.add(name)
            if name not in definitions:
                issues.append(f"{rel}: missing {name}")
                continue
            fn = definitions[name]
            loc = fn.get("_meta", {}).get("originalLocation", {})
            line = loc.get("start", {}).get("line", 0)
            if (
                loc.get("physicalFile") != str(f)
                or not 1 <= line <= len(code)
                or not code[line - 1].startswith(f"int {name}(")
            ):
                issues.append(f"{rel}: wrong original position {name}")
            if [p["id"]["name"] for p in fn["parameters"]] != ["x", "k"] or not has_return(
                fn["body"]
            ):
                issues.append(f"{rel}: missing signature or return {name}")
            if name in ("config_a", "config_b"):
                branch[name] = fn["body"]["body"][-1]["argument"].get("name")
        if branch:
            branches.append((branch.get("config_a"), branch.get("config_b")))
    if source == CASES and sorted(branches) != [("k", "x"), ("x", "k")]:
        issues.append("macro variants are not both present")
    if backend == "off" and frontends.get("cli", 0) != n:
        issues.append("unexpected frontend when native extraction is disabled")
    if backend == "required" and frontends.get("native", 0) != n:
        issues.append("native extractor not used for all units")
    return dict(
        files=len(requirements),
        compile_units=n,
        status=dict(status),
        frontends=dict(frontends),
        syntax_diagnostics=syntax,
        definition_checks=checked,
        unique_functions=len(seen),
        structural_issues=issues,
        conversions=dict(errors),
        partial=sorted(partial, key=lambda r: r["file"]),
        macro_return_pairs=sorted(branches),
    )


def run(engine, cc, backend, work, exam=None):
    entries, units = read_catalog()
    check_release(entries, units)
    source = CASES if exam is None else exam.resolve()
    if exam is None:
        include = source
        names = {source / (item + ".c"): set(unit.functions) for item, unit in units.items()}
    else:
        info = json.loads((source.parent / "key.json").read_text(encoding="utf8"))
        identities = decode(entries, source.parent / "key.json")
        # Refuse to attribute a modified anonymous question set to this release.
        original = work / "expected"
        write_views(original, entries, units, info["seed"])
        for folder in ("src", "support"):

            def files(base):
                return {
                    p.name: sha(p.read_bytes()) for p in (base / folder).iterdir() if p.is_file()
                }

            if files(source) != files(original / "exam"):
                raise ValueError("exam source or configuration differs from the frozen release")
        include = source / "support"
        names = {f: {f.stem} for f in (source / "src").glob("*.c")}
        if len(names) != 2 * len(entries):
            raise ValueError("incomplete exam")
    for file in SUPPORT_UNITS:
        names[include / file] = set()
    if set(names) != set(source.rglob("*.c")):
        raise ValueError("extra or missing source file")
    db = compilation_database(cc, names, source, include)
    db_file = work / "compile_commands.json"
    dump(db_file, db)
    trees = work / "trees"
    args = [
        "node",
        "--import",
        "tsx",
        "src/main.ts",
        "--language",
        "c-cpp",
        "--dumpAllAST",
        "--sourcePath",
        source,
        "--compileCommands",
        db_file,
        "--report",
        trees,
        "--astBackend",
        "clang",
        "--nativeExtractor",
        backend,
        "--workerCount",
        "3",
    ]
    subprocess.run(args, cwd=engine, check=True, timeout=600)
    report = audit_manifest(trees, db, source, names, backend)
    if exam is not None:
        for item in report["partial"]:
            item["id"] = identities[Path(item.pop("file")).stem]
        report["partial"].sort(key=lambda item: item["id"])
    report.update(
        scope="UAST structure only",
        dataset_sha256=fingerprint(),
        view="grouped" if exam is None else "exam",
        compiler=subprocess.check_output([cc, "--version"], text=True).splitlines()[0],
        node=subprocess.check_output(["node", "--version"], text=True).strip(),
        engine=git_info(engine),
        uast=git_info(engine.parent / "uast"),
    )
    if backend == "required":
        binary = engine / "native" / "clang-extractor" / "build" / "yasa-clang-extractor"
        if binary.is_file():
            report["local_extractor_sha256"] = sha(binary.read_bytes())
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--engine", type=Path, default=ENGINE)
    cli.add_argument("--cc", default="clang")
    cli.add_argument("--native", choices=["off", "required", "auto"], default="off")
    cli.add_argument("--exam", type=Path, help="instead inspect a locally generated exam directory")
    cli.add_argument("--report", type=Path, required=True)
    cli.add_argument("--strict", action="store_true", help="also fail on any conversion diagnostic")
    cli.add_argument("--keep", type=Path, help="new directory to keep CDB and UAST files")
    opts = cli.parse_args()
    if not (opts.engine / "src/main.ts").is_file():
        cli.error("pass --engine pointing to the YASA Engine source checkout")
    cc = shutil.which(opts.cc)
    if not cc:
        cli.error("Clang not found")
    params = (opts.engine.resolve(), str(Path(cc).absolute()), opts.native)
    if opts.keep:
        opts.keep.mkdir(parents=True, exist_ok=False)
        result = run(*params, opts.keep.resolve(), opts.exam)
    else:
        with tempfile.TemporaryDirectory(prefix="vf-uast-") as tmp:
            result = run(*params, Path(tmp), opts.exam)
    dump(opts.report, result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if (
        result["structural_issues"]
        or result["syntax_diagnostics"]
        or (opts.strict and result["partial"])
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
