"""Validate the finite-domain C11 benchmark and keep the question set versioned."""

import csv
import hashlib
import json
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CASES = ROOT / "cases"
SUPPORT_UNITS = ("helper.c", "bridge.c")
SUPPORT_FILES = ("shared.h", "palette.def", *SUPPORT_UNITS)
DOMAIN = [(x, k) for k in (0, 1) for x in range(4)]
VERSION = "c11-values-2.0"
FIELDS = ["group", "pair", "positive", "scene", "item", "level", "split"]
FUNC = re.compile(r"^int ([a-z][a-z0-9_]*_[ab])\(int x, int k\) \{\n.*?^\}$", re.M | re.S)


@dataclass
class Unit:
    title: str
    context: str
    functions: dict


def parse_unit(path):
    """Read the narrowly specified layout of our fixtures, not arbitrary C."""
    text = path.read_text(encoding="utf8")
    # Comments at column 1 delimit scenes. Static support precedes the first pair.
    title, rest = text.split("\n", 1)
    parts = re.split(r"^// (.+)\n", rest, flags=re.M)
    if not title.startswith("// ") or len(title.split("->")) != 3 or len(parts) < 3:
        raise ValueError(f"expected a three-part title and scene comments: {path}")
    functions = {}
    for scene, section in zip(parts[1::2], parts[2::2]):
        matches = list(FUNC.finditer(section))
        if len(matches) != 2 or FUNC.sub("", section).strip():
            raise ValueError(f"expected exactly two complete functions: {path}: {scene}")
        base = matches[0][1][:-2]
        for match, side in zip(matches, "ab"):
            name = match[1]
            if name != f"{base}_{side}" or name in functions:
                raise ValueError(f"bad or duplicate pair: {path}: {name}")
            functions[name] = (scene, match[0])
    if FUNC.search(parts[0]):
        raise ValueError(f"unlabelled case in preamble: {path}")
    return Unit(title[3:], parts[0].strip(), functions)


def read_catalog(root=ROOT):
    entries = {}
    by_item = defaultdict(list)
    flags = defaultdict(set)
    titles = set()
    with (root / "expected.csv").open(encoding="utf8", newline="") as f:
        reader = csv.DictReader(f, strict=True)
        if reader.fieldnames != FIELDS:
            raise ValueError(f"expected columns {FIELDS}")
        for row in reader:
            if None in row or not all(v and v.strip() == v for v in row.values()):
                raise ValueError(f"invalid CSV fields at {reader.line_num}")
            pair, item = row["pair"], row["item"]
            if (
                not re.fullmatch(r"[a-z][a-z0-9_]*(?:@[01])?", pair)
                or not re.fullmatch(r"(?:accuracy|completeness)(?:/[a-z][a-zA-Z0-9]*){2}", item)
                or pair in entries
                or row["positive"] not in ("a", "b")
                or row["group"] not in {"memory", "control", "language", "calls", "application"}
                or row["level"] not in {"1", "2", "3"}
                or row["split"] not in {"core", "review"}
                or row["scene"] in titles
            ):
                raise ValueError(f"invalid or duplicate entry at {reader.line_num}: {pair}")
            titles.add(row["scene"])
            entries[pair] = row
            by_item[item].append(row)
            base, _, flag = pair.partition("@")
            flags[base].add(flag)
    if not entries:
        raise ValueError("empty catalog")
    for base, choices in flags.items():
        if choices not in ({""}, {"0", "1"}):
            raise ValueError(f"incomplete or ambiguous configurations for {base}")
        if choices == {"0", "1"} and entries[base + "@0"]["item"] != entries[base + "@1"]["item"]:
            raise ValueError(f"configurations must share one item: {base}")

    files = {
        f.relative_to(root / "cases").as_posix()
        for f in (root / "cases").rglob("*")
        if f.is_file() and f.suffix in (".h", ".c", ".def")
    }
    planned = {item + ".c" for item in by_item} | set(SUPPORT_FILES)
    if files != planned:
        raise ValueError(f"source/manifest mismatch: {sorted(files ^ planned)}")

    units, seen = {}, set()
    for item, rows in by_item.items():
        unit = parse_unit(root / "cases" / (item + ".c"))
        axis = "准确度" if item.startswith("accuracy/") else "完整度"
        if not unit.title.startswith(axis + "->") or unit.title in seen:
            raise ValueError(f"bad or repeated evaluation path: {unit.title}")
        seen.add(unit.title)
        if len({r["split"] for r in rows}) != 1:
            raise ValueError(f"split crosses one item: {item}")
        required = {r["pair"].partition("@")[0] + "_" + s for r in rows for s in "ab"}
        if set(unit.functions) != required:
            raise ValueError(
                f"unmatched function(s) in {item}: {sorted(required ^ set(unit.functions))}"
            )
        for r in rows:
            base, _, flag = r["pair"].partition("@")
            scene = unit.functions[base + "_a"][0]
            if not flag and scene != r["scene"]:
                raise ValueError(f"scene mismatch: {base}")
            if flag and ("USE_FIRST" not in unit.context or "USE_FIRST=" + flag not in r["scene"]):
                raise ValueError(f"configuration missing in {base}")
        units[item] = unit
    return entries, units


def manifest():
    return read_catalog()[0]


def expected(entries):
    return {f"{pair}.{s}": s == row["positive"] for pair, row in entries.items() for s in "ab"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(root=ROOT):
    paths = [root / "expected.csv"] + sorted(
        p for p in (root / "cases").rglob("*") if p.suffix in {".c", ".h", ".def"}
    )
    data = {p.relative_to(root).as_posix(): sha(p.read_bytes()) for p in paths}
    return sha(json.dumps([VERSION, DOMAIN, data], sort_keys=True).encode())


def protocol_hash():
    files = ["bench.py", "catalog.py", "runtime.py", "scoring.py", "delivery.py"]
    return sha(
        json.dumps(
            {name: sha((ROOT / name).read_bytes()) for name in files}, sort_keys=True
        ).encode()
    )


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8")


def inventory(entries, units):
    return dict(
        version=VERSION,
        dataset_sha256=fingerprint(),
        protocol_sha256=protocol_hash(),
        items=len(units),
        function_count=sum(len(u.functions) for u in units.values()),
        scenes=len(entries),
        judgments=2 * len(entries),
        core=sum(r["split"] == "core" for r in entries.values()),
        review=sum(r["split"] == "review" for r in entries.values()),
    )
