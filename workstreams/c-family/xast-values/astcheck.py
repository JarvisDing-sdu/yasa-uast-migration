"""Check C-family --dumpAllAST manifests and trees. No analysis checkers run here."""

from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import subprocess as sp
import tempfile
import time

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[2]
ENGINE = REPO / "engine"
LLVM = REPO / "runtime/llvm-23.1.8/bin"
BINARY = ENGINE / "native/clang-extractor/build/yasa-clang-extractor"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, content):
    path.write_text(
        json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )


def space(path):
    if shutil.disk_usage(path).free < 3 * 1024**3:
        raise RuntimeError(f"less than 3 GiB free on {path}")


def snapshot(repo):
    """Account for locally changed source files, including untracked files."""

    def git(*args):
        return sp.check_output(["git", "-C", repo, *args])

    files = sorted(
        set(
            git(
                "ls-files",
                "-z",
                "--cached",
                "--others",
                "--exclude-standard",
                "--",
                "src",
                "native/clang-extractor",
                "parser-C/src",
                "parser-CPP/src",
                "specification",
                "package.json",
                "yarn.lock",
            ).split(b"\0")
        )
        - {b""}
    )
    digest = hashlib.sha256()
    for name in files:
        p = repo / name.decode()
        if p.is_file():
            digest.update(name + b"\0" + hashlib.sha256(p.read_bytes()).digest())
    return dict(
        head=git("rev-parse", "HEAD").decode().strip(),
        dirty=bool(git("status", "--porcelain")),
        source_sha256=digest.hexdigest(),
    )


def environment(cc, backend):
    return dict(
        engine=snapshot(ENGINE),
        uast=snapshot(REPO / "uast"),
        compiler=sp.check_output([cc, "--version"], text=True).splitlines()[0],
        node=sp.check_output(["node", "--version"], text=True).strip(),
        native=backend,
        extractor_sha256=sha(BINARY.read_bytes())
        if backend == "required" or (backend == "auto" and BINARY.exists())
        else None,
    )


def verify_manifest(folder, rows, backend, inspect=None, engine=ENGINE):
    m = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
    results = m["results"]
    n = len(rows)
    if (
        not n
        or m["language"] != "c-cpp"
        or m["astBackend"] != "clang"
        or m["coverage"] != "compilation_database_entries"
        or m["total"] != n
        or m["completed"] != n
        or len(results) != n
        or len({r["entryId"] for r in results}) != n
        or Counter(r["file"] for r in rows) != Counter(r["sourceFile"] for r in results)
    ):
        raise ValueError("Incomplete CDB or mismatched manifest")
    outputs = set()
    report = []
    for r in results:
        src = Path(r["sourceFile"])
        state = r["status"]
        output = r.get("output")
        converted = False
        if output:
            path = (folder / output).resolve()
            if not path.is_relative_to(folder.resolve()) or path in outputs:
                raise ValueError(f"Unexpected or reused output {output}")
            outputs.add(path)
            tree = json.loads(path.read_bytes())
            converted = tree.get("type") == "CompileUnit" and isinstance(
                tree.get("body"), list
            )
            if converted and inspect:
                inspect(src, tree, r)
            del tree
        good = state in ("no_syntax_errors", "partial_conversion")
        if good and (
            not converted
            or r["exitCode"] != 0
            or (state == "partial_conversion") != bool(r["conversionDiagnostics"])
        ):
            raise ValueError(f"Inconsistent tree, status or diagnostics for {src}")
        frontend = (r.get("frontend") or {}).get("actual")
        if (
            good
            and frontend
            not in {
                "required": {"native"},
                "off": {"cli"},
                "auto": {"native", "cli-fallback", "cli"},
            }[backend]
        ):
            raise ValueError(f"Unexpected parser for {src}: {frontend}")
        report.append(
            dict(
                file=str(src),
                entry=r["entryId"],
                language=r.get("language"),
                error=r.get("error"),
                status=state,
                root=converted,
                exit=r["exitCode"],
                frontend=frontend,
                syntax=r.get("diagnostics"),
                diagnostics=r.get("conversionDiagnostics") or {},
            )
        )
    return report


def totals(results):
    if not results or len({r["entry"] for r in results}) != len(results):
        raise ValueError("Empty result set or repeated CDB entry")
    reasons = Counter()
    incidence = Counter()
    for r in results:
        reasons.update(r["diagnostics"])
        incidence.update(r["diagnostics"].keys())
    return dict(
        failures=dict(Counter(r["error"] for r in results if r["error"])),
        units=len(results),
        files=len({r["file"] for r in results}),
        roots=sum(r["root"] for r in results),
        states=dict(Counter(r["status"] for r in results)),
        frontends=dict(Counter(r["frontend"] for r in results)),
        syntax=sum(r["syntax"] or 0 for r in results),
        missing_syntax_counts=sum(r["syntax"] is None for r in results),
        partial_units=sum(r["status"] == "partial_conversion" for r in results),
        conversion_reports=sum(reasons.values()),
        reasons=dict(reasons.most_common()),
        affected_units=dict(incidence.most_common()),
    )


def run(
    rows,
    source,
    work,
    batch=32,
    backend="required",
    workers=3,
    inspect=None,
    engine=ENGINE,
):
    if not rows or batch < 1 or workers < 1:
        raise ValueError("CDB and positive batch/worker sizes required")
    results = []
    elapsed = 0.0
    for start in range(0, len(rows), batch):
        space(work)
        space(REPO)
        chunk = rows[start : start + batch]
        with tempfile.TemporaryDirectory(dir=work, prefix="trees-") as folder:
            tmp = Path(folder)
            db = tmp / "compile_commands.json"
            save(db, chunk)
            trees = tmp / "trees"
            cmd = [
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
                db,
                "--report",
                trees,
                "--astBackend",
                "clang",
                "--nativeExtractor",
                backend,
                "--workerCount",
                str(workers),
            ]
            t = time.monotonic()
            p = sp.run(cmd, cwd=engine, capture_output=True, text=True, timeout=1200)
            elapsed += time.monotonic() - t
            if p.returncode not in (0, 2) or not (trees / "manifest.json").exists():
                raise RuntimeError(
                    f"dump failed at {start}, code {p.returncode}: {(p.stdout + p.stderr)[-1800:]}"
                )
            verified = verify_manifest(trees, chunk, backend, inspect)
            if (p.returncode == 2) != any(r["exit"] != 0 for r in verified):
                raise RuntimeError("Exit status does not match per-unit report")
            results.extend(verified)
    return results, round(elapsed, 3)
