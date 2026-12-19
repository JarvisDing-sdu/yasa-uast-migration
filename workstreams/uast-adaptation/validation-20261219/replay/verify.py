"""Check the exact source, command and tree for every requested translation unit."""
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

from look import D, pos, trees, walk
from witnesses import tests, check, name

ROOT = Path(os.environ["ROOT"]).resolve()
if not __debug__:
    raise RuntimeError("Assertions must be enabled")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_input(tree, row, record, database):
    assert tree["type"] == "CompileUnit" and tree["language"] == row["language"]
    assert tree["_meta"]["parseErrors"] == []
    dump = tree["_meta"]["compilerDump"]
    assert dump["entryId"] == row["entryId"]
    assert dump["sourceFile"] == record["file"]
    assert dump["directory"] == record["directory"]
    assert dump["compilationDatabase"] == str(database)
    assert dump["argv"] == (record["arguments"] if "arguments" in record else shlex.split(record["command"]))
    assert tree["_meta"]["clangBackend"]["unsupported"] == row["conversionDiagnostics"]


def verify(run, project):
    file, names = tests[project]
    target = str(D / project / file)
    directory = D / run / project
    single_path = directory.with_suffix(".probe.json")
    db = D / (project + "-build/compile_commands.json")
    manifest = json.loads((directory / "manifest.json").read_text())
    records = json.loads(db.read_text())
    expected = {record["file"]: record for record in records}
    rows = manifest["results"]
    assert target in expected
    assert len(records) == len(expected) == manifest["total"] == manifest["completed"] == len(rows)
    assert set(expected) == {row["sourceFile"] for row in rows}
    assert len({row["entryId"] for row in rows}) == len({row["output"] for row in rows}) == len(rows)
    assert all(row["output"] and row["exitCode"] == row["diagnostics"] == 0 for row in rows)
    assert all(row["frontend"]["actual"] == "native" for row in rows)
    engine = D/"base-engine" if run=="before" else ROOT/"engine"
    for line in (directory.parent/"mapper.sha").read_text().splitlines():
        value, path = line.split()
        assert digest(engine/path)==value
    assert digest(db)==directory.with_suffix(".db.sha").read_text().split()[0]
    if not single_path.exists():
        subprocess.run(["node", "--import", "tsx", "src/main.ts", "--language", "c-cpp", "--dumpAST",
                        "--sourcePath", target, "--compileCommands", str(db), "--report", str(single_path)],
                       cwd=engine, check=True)
    single = json.loads(single_path.read_text())
    counts, calls, defs = Counter(), Counter(), Counter()
    profiles = defaultdict(Counter)
    checked = []
    verified = 0
    for row, tree in trees(run, project):
        source = row["sourceFile"]
        verify_input(tree, row, expected[source], db)
        verified += 1
        if source == target:
            verify_input(single, row, expected[source], db)
            checked = check(tree, project)
            assert checked == check(single, project) == names
        for n in walk(tree):
            ty = n["type"]
            counts[ty] += 1
            meta = n.get("_meta", {})
            clang_kind = meta.get("clang",{}).get("kind")
            group = None
            if ty == "Identifier" and meta.get("clangDependent"):
                group = "dependent identifier"
            elif ty == "MemberAccess" and meta.get("clangDependent"):
                group = "dependent member"
            elif ty == "NewExpression" and clang_kind == "CXXUnresolvedConstructExpr":
                group = "unresolved construction"
            elif ty == "Noop" and clang_kind in ("BinaryOperator","CompoundAssignOperator","CXXDefaultInitExpr"):
                group = "missing operand or default"
            if not group and ty not in ("CallExpression", "FunctionDefinition"):
                continue
            f, line = pos(n)
            path = os.path.relpath(f,D) if f else "?"
            if group:
                profiles[group][f"{path}|{line}|{clang_kind}"] += 1
            else:
                cal = n["callee"] if ty == "CallExpression" else (n.get("id") or {})
                key = "|".join([row["entryId"], path, str(line), name(cal) or "<expression>"])
                (calls if ty=="CallExpression" else defs)[key] += 1
        del tree
    assert verified == len(records) and checked == names
    audit = dict(assertions=checked, single_and_bulk=True, inputs_verified=verified, counts=counts,
                 calls=calls, definitions=defs, source_sites=profiles, single_sha256=digest(single_path))
    directory.with_suffix(".audit.json").write_text(json.dumps(audit,ensure_ascii=False))
    print(run,project,verified,checked,sum(calls.values()),sum(defs.values()),flush=True)


if __name__ == "__main__":
    for project in sys.argv[2:] or list(tests):
        verify(sys.argv[1], project)
