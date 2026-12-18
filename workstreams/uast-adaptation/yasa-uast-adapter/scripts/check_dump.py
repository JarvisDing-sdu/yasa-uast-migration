"""Read a YASA C/C++ batch manifest. Do not infer semantic correctness."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

OK = {"no_syntax_errors", "partial_conversion", "syntax_errors"}


def read_object(path):
    with path.open(encoding="utf-8") as stream:
        data = json.load(stream)
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: expected JSON object")
    return data


def count(value, field):
    if type(value) is not int or value < 0:
        raise ValueError(f"invalid count: {field}")
    return value


def check_tree(directory, item):
    name = item.get("output")
    if not isinstance(name, str) or not name or Path(name).name != name:
        raise ValueError("missing or non-local output name")
    path = directory / name
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing output or not a regular local file")
    tree = read_object(path)
    if tree.get("type") != "CompileUnit":
        raise ValueError("unexpected UAST root")
    meta = tree.get("_meta")
    dump = meta.get("compilerDump") if isinstance(meta, dict) else None
    if not isinstance(dump, dict) or any(dump.get(k) != item.get(k) for k in ("entryId", "sourceFile", "status")):
        raise ValueError("compilerDump identity or status mismatch")
    errors = meta.get("parseErrors", [])
    if not isinstance(errors, list) or len(errors) != item.get("diagnostics", 0):
        raise ValueError("syntax diagnostics disagree with tree")
    if dump.get("backend") == "clang" or "clangBackend" in meta:
        backend = meta.get("clangBackend")
        if not isinstance(backend, dict) or backend.get("unsupported") != item.get("conversionDiagnostics", {}):
            raise ValueError("conversion diagnostics disagree with tree")
        expected = "partial" if backend["unsupported"] else "converted"
        if backend.get("status") != expected:
            raise ValueError("conversion status disagrees with tree")


def inspect(args):
    doc = read_object(args.manifest)
    rows = doc.get("results")
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError("expected a dumpAllAST manifest with a results array")
    total = count(doc.get("total"), "total")
    completed = count(doc.get("completed"), "completed")
    issues, seen = [], set()
    statuses, reasons, frontends = Counter(), Counter(), Counter()
    verified = exported = syntax = 0
    if not total or total != completed or completed != len(rows):
        issues.append("empty or incomplete manifest")
    if args.expected is not None and total != args.expected:
        issues.append("selected count does not match independent count")
    for pos, row in enumerate(rows):
        key = row.get("entryId")
        if not isinstance(key, str) or not key or key in seen:
            issues.append(f"row {pos}: missing or duplicated entryId")
            continue
        seen.add(key)
        state = row.get("status")
        if not isinstance(state, str):
            raise ValueError(f"{key}: missing status")
        statuses[state] += 1
        if state not in OK or row.get("exitCode") != 0:
            issues.append(f"{key}: {state} or unsuccessful exit")
            continue
        exported += 1
        diagnostics = count(row.get("diagnostics"), "diagnostics")
        syntax += diagnostics
        if diagnostics or state == "syntax_errors":
            issues.append(f"{key}: syntax diagnostics or syntax_errors status")
        details = row.get("conversionDiagnostics", {})
        if not isinstance(details, dict):
            raise ValueError(f"{key}: invalid conversionDiagnostics")
        for kind, number in details.items():
            reasons[kind] += count(number, kind)
        if state == "no_syntax_errors" and any(details.values()):
            issues.append(f"{key}: clean status with conversion diagnostics")
        frontend = row.get("frontend")
        if isinstance(frontend, dict) and isinstance(frontend.get("actual"), str):
            frontends[frontend["actual"]] += 1
        if not args.manifest_only:
            try:
                check_tree(args.manifest.parent, row)
                verified += 1
            except (OSError, ValueError, RecursionError) as error:
                issues.append(f"{key}: {error}")
    return dict(expected=args.expected, selected=total, completed=completed,
                reported_exports=exported, verified_roots=None if args.manifest_only else verified,
                statuses=statuses, actual_frontends=frontends, syntax_diagnostics=syntax,
                conversion_occurrences=reasons, issues=issues, semantic_assertions="not evaluated")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("manifest", type=Path)
    cli.add_argument("--expected", type=int, help="independently established unit count")
    cli.add_argument("--manifest-only", action="store_true", help="do not read UAST files")
    cli.add_argument("--strict", action="store_true", help="require expected count, verified roots and zero partial conversions")
    args = cli.parse_args()
    if args.expected is not None and args.expected < 1:
        cli.error("--expected must be positive")
    if args.strict and (args.expected is None or args.manifest_only):
        cli.error("--strict requires --expected and access to the exported trees")
    try:
        result = inspect(args)
    except (OSError, ValueError, RecursionError) as error:
        cli.error(str(error))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if result["issues"]:
        return 1
    if args.strict and (result["statuses"]["partial_conversion"] or any(result["conversion_occurrences"].values())):
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
