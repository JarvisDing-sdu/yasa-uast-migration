"""Compare selected operations in the 16 numerical API clients with emitted trees.

The source recognizers describe only the explicit, one-line idioms in our drivers.
They do not attempt to parse C or infer library behaviour.
"""

from collections import Counter
from pathlib import Path
import argparse
import json
import re
import tempfile
from astcheck import ROOT, LLVM, environment, run, save, sha, totals
from api_checks import API
from projects import PROJECTS, PLAN, matches_database
from check_trees import structures
from family import digest

ANCHORS = ROOT / "real/anchors.json"
META = {"_meta", "comments", "loc", "parent", "range"}


def walk(t):
    if isinstance(t, dict):
        if "type" in t:
            yield t
        for name, child in t.items():
            if name not in META:
                yield from walk(child)
    elif isinstance(t, list):
        for child in t:
            yield from walk(child)


def original(n, f):
    loc = n.get("_meta", {}).get("originalLocation", {})
    return (
        loc.get("start", {}).get("line") if loc.get("physicalFile") == str(f) else None
    )


def identifier(n):
    return n.get("name") if n.get("type") == "Identifier" else None


def number(n):
    if n.get("type") == "Literal" and type(n.get("value")) is int:
        return n["value"]
    return None


def as_output(n):
    if identifier(n) == "out":
        return 0
    if (
        n.get("type") == "BinaryExpression"
        and n.get("operator") == "+"
        and identifier(n.get("left", {})) == "out"
    ):
        return number(n.get("right", {}))
    return None


def assignment(n):
    left = n.get("left", {})
    if (
        n.get("operator") == "="
        and left.get("type") == "MemberAccess"
        and left.get("computed") is True
        and identifier(left.get("object", {})) == "out"
    ):
        return number(left.get("property", {}))
    return None


def callee(n):
    f = n.get("callee", {})
    return identifier(f) or identifier(f.get("property", {}))


def by_source(lines, queries):
    # Source positions are defined on our checked-in clients, prior to the dump.
    calls = []
    slots = []
    # Avoid the support types defined before observe(), e.g. an override in LevelDB.
    starts = [i for i, s in enumerate(lines, 1) if s.startswith("int observe(")]
    if len(starts) != 1:
        raise ValueError("one observe function required")
    start = starts[0]
    for q in queries:
        written, expected = q if isinstance(q, list) else (q, q)
        pat = re.compile(r"\b" + re.escape(written) + r"(?:<\w+>)?\s*\(")
        positions = [
            i for i, s in enumerate(lines, 1) if i > start for _ in pat.finditer(s)
        ]
        if not positions:
            raise ValueError(f"unused anchor {written}")
        calls.extend((expected, pos) for pos in positions)
    for idx, s in enumerate(lines, 1):
        if idx <= start:
            continue
        slots.extend(
            (int(x), idx, "assign") for x in re.findall(r"\bout\[(\d+)\]\s*=(?!=)", s)
        )
        slots.extend(
            (int(x or 0), idx, "argument")
            for x in re.findall(r",\s*out(?:\s*\+\s*(\d+))?\s*\)", s)
        )
    if sorted(v for v, _, _ in slots) != list(range(4)):
        raise ValueError("expect one source site per output")
    return start, sorted(calls), sorted(slots)


def inspect(f, tree, queries):
    lines = f.read_text(encoding="utf8").splitlines()
    start, expected, slots = by_source(lines, queries)
    defs = [
        v
        for v in tree["body"]
        if v.get("type") == "FunctionDefinition"
        and identifier(v.get("id", {})) == "observe"
    ]
    if len(defs) != 1:
        raise ValueError(f"{f.name}: expected exactly one observe definition")
    fn = defs[0]
    formal = [identifier(i["id"]) for i in fn.get("parameters", [])]
    signature = formal == ["x", "k", "out"] and original(fn, f) == start
    names = {v[0] for v in expected}
    actual = []
    observed = []
    for n in walk(fn["body"]):
        pos = original(n, f)
        if n.get("type") == "CallExpression":
            name = callee(n)
            if name in names:
                actual.append((name, pos))
            for arg in n.get("arguments", []):
                slot = as_output(arg)
                if slot is not None:
                    observed.append((slot, pos, "argument"))
        if n.get("type") == "AssignmentExpression":
            slot = assignment(n)
            if slot is not None:
                observed.append((slot, pos, "assign"))
    same_calls = Counter(actual) == Counter(expected)
    same_slots = Counter(observed) == Counter(slots)
    return dict(
        signature=signature,
        names_and_lines=same_calls,
        outputs_and_lines=same_slots,
        passed=signature and same_calls and same_slots,
        calls=expected,
        outputs=slots,
        found_calls=sorted(actual, key=str),
        found_outputs=sorted(observed, key=str),
        body_shape_sha256=digest(structures(fn["body"])),
    )


def client_db(work, reference):
    contracts = json.loads(API.read_bytes())
    rows = []
    for key, r in contracts.items():
        if not matches_database(key, work, reference["projects"][key]):
            raise ValueError(f"library build changed: {key}")
        cpp = PROJECTS[key]["language"] == "C++"
        src = ROOT / "real/api" / (key + (".cpp" if cpp else ".c"))
        args = [
            str(LLVM / ("clang++" if cpp else "clang")),
            "-std=c++20" if cpp else "-std=c11",
            "-O2",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-pedantic",
            *r["options"],
        ]
        for inc in r["include"]:
            base, _, sub = inc.partition("/")
            args += ["-isystem", str(work / base / key / sub)]
        rows.append(
            dict(
                file=str(src),
                directory=str(src.parent),
                arguments=args + ["-c", str(src)],
            )
        )
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("build", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument(
        "--summary", type=Path, default=ROOT / "evidence/projects/summary.json"
    )
    args = p.parse_args()
    ref = json.loads(args.summary.read_bytes())
    anchors = json.loads(ANCHORS.read_bytes())
    if ref["plan_sha256"] != sha(PLAN.read_bytes()) or set(PROJECTS) != set(anchors):
        raise ValueError("project manifest mismatch")
    rows = client_db(args.build.resolve(), ref)
    report = dict(
        scope="Selected source locations and output sites in API clients; not a call graph",
        plan_sha256=ref["plan_sha256"],
        anchors_sha256=sha(ANCHORS.read_bytes()),
        backends={},
    )
    good = True
    for backend in ("required", "off"):
        clients = {}

        def examine(f, tree, r):
            clients[f.stem] = dict(
                sha256=sha(f.read_bytes()),
                diagnostics=r.get("conversionDiagnostics") or {},
                **inspect(f, tree, anchors[f.stem]),
            )

        with tempfile.TemporaryDirectory(prefix="vf-clients-") as tmp:
            results, _ = run(
                rows,
                ROOT / "real/api",
                Path(tmp),
                batch=len(rows),
                backend=backend,
                workers=2,
                inspect=examine,
            )
        summary = totals(results)
        failed = [key for key in PROJECTS if not clients.get(key, {}).get("passed")]
        if (
            failed
            or summary["syntax"]
            or summary["missing_syntax_counts"]
            or summary["failures"]
        ):
            good = False
        report["backends"][backend] = dict(
            environment=environment(LLVM / "clang", backend),
            summary=summary,
            clients=clients,
            failed=failed,
        )
        print(
            backend,
            len(clients),
            sum(len(r["calls"]) for r in clients.values()),
            failed,
            flush=True,
        )
    save(args.out, report)
    if not good:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
