"""One versioned roster for the frozen C11 base, new C11 cases and C++20."""

from collections import Counter, defaultdict
from dataclasses import dataclass
import csv
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
ORIGINAL = ROOT.parent / "yasa-c-extension/benchmark/value-flow"
# Reuse the frozen fixture parser, observation protocol and scorer without
# modifying the older C-only release or copying its cases.
sys.path.insert(0, str(ORIGINAL))
try:
    import catalog
    import runtime
    import scoring
finally:
    sys.path.pop(0)
if any(
    Path(m.__file__).resolve().parent != ORIGINAL for m in [catalog, runtime, scoring]
):
    raise ImportError("C11 base modules are shadowed")
BASE = "c11-base"
C_EXT = "c11-extension"
CPP = "cpp20"
LANG = {BASE: "c", C_EXT: "c", CPP: "cpp"}
C_EXT_SUPPORT = ("c_api.h", "c_api.c", "weights.inc")
CPP_SUPPORT = (*C_EXT_SUPPORT, "bridge.hpp", "bridge.cpp", "policy.hpp")
SUFFIX = {"c": ".c", "cpp": ".cpp"}
SHARED = ROOT / "cases/shared"
RULES = json.loads((ROOT / "rules.json").read_text(encoding="utf8"))
VERSION = RULES["version"]
LOCK = ROOT / "release.json"
PROTOCOL = ("family.py", "build.py", "assess.py", "shipping.py", "grade.py")
READABLE = re.compile(
    r"^(?:accuracy|completeness)/[a-z][a-zA-Z0-9]*/[a-z][a-zA-Z0-9]*$"
)
KEY = re.compile(r"^[a-z][a-z0-9_]*$")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(obj):
    return sha(
        json.dumps(
            obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()
    )


def dump(file, data):
    file.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )


def base_check():
    entries, units = catalog.read_catalog()
    release = json.loads((ORIGINAL / "release.json").read_text(encoding="utf8"))
    if release != catalog.inventory(entries, units):
        raise ValueError("C11 base does not match its release")
    return entries, units


def check_rules(rules):
    grid = [
        (x, k) for k in rules["observation"]["k"] for x in rules["observation"]["x"]
    ]
    if (
        rules["scope"] != "return_value_dependence"
        or grid != catalog.DOMAIN
        or rules["observation"]["order"] != "k_then_x"
        or rules["standards"] != {"c": "c11", "cpp": "c++20"}
        or rules["prediction"]
        != {
            "columns": ["id", "prediction"],
            "labels": ["T", "F"],
            "missing": "reject",
            "duplicates": "reject",
            "extra": "reject",
        }
        or rules["cohorts"] != list(LANG)
        or rules["pair"] != "both_members_correct"
        or rules["T"] != "exists_fixed_k_with_two_distinct_return_values"
        or rules["F"] != "constant_within_every_fixed_k"
        or rules["audit"]
        != {
            "compilers": [["clang", "clang++"], ["gcc", "g++"]],
            "optimization": ["0", "2"],
            "orders": ["forward", "reverse", "rotate"],
        }
        or rules["levels"] != [1, 2, 3]
        or rules["axes"] != ["accuracy", "completeness"]
        or rules["splits"] != ["core", "review"]
        or rules["exclude_from_score"]
        != ["parser_diagnostics", "external_library_observations", "boundary_probes"]
        or rules["observation"]["function"] != "int f(int x, int k)"
        or any(type(n) is not int for row in grid for n in row)
    ):
        raise ValueError("evaluation rules differ from the implemented contract")


def support(cohort):
    if cohort == BASE:
        return {n: catalog.CASES / n for n in catalog.SUPPORT_FILES}
    if cohort not in LANG:
        raise ValueError("unknown cohort")
    return {n: SHARED / n for n in (C_EXT_SUPPORT if cohort == C_EXT else CPP_SUPPORT)}


def path_for(row):
    base = catalog.CASES if row["cohort"] == BASE else ROOT / "cases" / row["language"]
    return base / (row["item"] + SUFFIX[row["language"]])


def source_link(row):
    p = path_for(row)
    return (
        str(p.relative_to(ROOT))
        if p.is_relative_to(ROOT)
        else "../" + str(p.relative_to(ROOT.parent))
    )


def group_rows(entries, field):
    by = defaultdict(dict)
    for pair, row in entries.items():
        by[row[field]][pair] = row
    return dict(by)


def extension(root, entries, units):
    rows = {}
    seen = {r["scene"] for r in entries.values()}
    with (root / "expected.csv").open(encoding="utf8", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != ["language", *catalog.FIELDS]:
            raise ValueError("bad columns")
        for r in reader:
            if None in r or not all(v and v.strip() == v for v in r.values()):
                raise ValueError("missing or padded data")
            lang = r["language"]
            key = r["pair"]
            if (
                lang not in SUFFIX
                or not KEY.fullmatch(key)
                or not key.startswith("ce_" if lang == "c" else "cx_")
                or key in rows
                or key in entries
                or r["positive"] not in ("a", "b")
                or r["level"] not in {str(v) for v in RULES["levels"]}
                or r["split"] not in RULES["splits"]
                or not READABLE.fullmatch(r["item"])
                or r["group"] != r["item"].split("/")[1]
                or r["item"] in units
                or r["scene"] in seen
            ):
                raise ValueError(f"invalid or duplicate row {reader.line_num}: {key}")
            seen.add(r["scene"])
            rows[key] = dict(**r, cohort=C_EXT if lang == "c" else CPP)
    if {r["language"] for r in rows.values()} != set(SUFFIX):
        raise ValueError("both language extensions required")
    files = {root / "cases/shared" / name for name in CPP_SUPPORT}
    titles = {u.title for u in units.values()}
    extras = {}
    for item, group in group_rows(rows, "item").items():
        if len(group) != 4 or any(
            len({r[f] for r in group.values()}) != 1
            for f in ("split", "language", "group")
        ):
            raise ValueError(f"inconsistent cohort, split or count in {item}")
        row = next(iter(group.values()))
        lang = row["language"]
        src = root / "cases" / lang / (item + SUFFIX[lang])
        files.add(src)
        unit = catalog.parse_unit(src)
        axis = "准确度" if item.startswith("accuracy/") else "完整度"
        if not unit.title.startswith(axis + "->") or unit.title in titles:
            raise ValueError(f"duplicate title or wrong assessment axis: {item}")
        titles.add(unit.title)
        if set(unit.functions) != {f"{key}_{s}" for key in group for s in "ab"}:
            raise ValueError(f"source/roster mismatch in {item}")
        for pair, r in group.items():
            bodies = set()
            for side in "ab":
                scene, content = unit.functions[pair + "_" + side]
                if scene != r["scene"]:
                    raise ValueError(f"scene differs for {pair}")
                bodies.add(content.split("{", 1)[1].strip())
            if len(bodies) != 2:
                raise ValueError(f"identical pair {pair}")
        extras[item] = unit
    actual = {
        p
        for p in (root / "cases").rglob("*")
        if p.is_file() and p.name != ".clang-format"
    }
    if files != actual:
        raise ValueError(f"orphaned or missing source: {files ^ actual}")
    return rows, extras


def split_id(key):
    pair, side = key.rsplit(".", 1)
    if side not in ("a", "b"):
        raise ValueError("bad side")
    return pair, side


def symbol(key):
    pair, side = split_id(key)
    return pair.partition("@")[0] + "_" + side


def label_from_grid(values):
    """Independent check against the pairwise definition, including F rows varying by k."""
    if len(values) != len(catalog.DOMAIN) or any(type(x) is not int for x in values):
        raise ValueError("expected exactly eight integer returns")
    return any(
        values[i] != values[j]
        for i, (_, k) in enumerate(catalog.DOMAIN)
        for j, (_, other) in enumerate(catalog.DOMAIN)
        if other == k
    )


@dataclass
class Bank:
    entries: dict
    units: dict
    dataset: str

    @classmethod
    def load(cls):
        check_rules(RULES)
        orig, units = base_check()
        rows = {k: dict(**r, cohort=BASE, language="c") for k, r in orig.items()}
        more, new_units = extension(ROOT, rows, units)
        rows.update(more)
        units.update(new_units)
        unique = {}
        for key in catalog.expected(rows):
            pair, _ = split_id(key)
            unit = units[rows[pair]["item"]]
            # Two configurations may intentionally share a function body.
            context = unit.context
            variant = (pair.partition("@")[2] or "0") if "USE_FIRST" in context else ""
            body = unit.functions[symbol(key)][1].partition("{")[2]
            content = (rows[pair]["language"], variant, context, body)
            if content in unique:
                raise ValueError(
                    f"duplicate question under same context: {key} and {unique[content]}"
                )
            unique[content] = key
        hashed = {
            str(p.relative_to(ROOT)): sha(p.read_bytes())
            for p in sorted((ROOT / "cases").rglob("*"))
            if p.is_file() and p.name != ".clang-format"
        }
        data = digest(
            [
                RULES,
                catalog.fingerprint(),
                sha((ROOT / "expected.csv").read_bytes()),
                hashed,
            ]
        )
        return cls(rows, units, data)

    def truth(self):
        return catalog.expected(self.entries)

    def index(self):
        return group_rows(self.entries, "cohort")

    def inventory(self):
        def stats(group):
            return dict(
                items=len({r["item"] for r in group.values()}),
                scenes=len(group),
                judgments=len(group) * 2,
                symbols=len({symbol(key) for key in catalog.expected(group)}),
                splits=dict(Counter(r["split"] for r in group.values())),
                axes=dict(Counter(r["item"].split("/")[0] for r in group.values())),
                levels=dict(Counter(r["level"] for r in group.values())),
            )

        return dict(
            version=VERSION,
            scope=RULES["scope"],
            dataset_sha256=self.dataset,
            base_sha256=catalog.fingerprint(),
            protocol_sha256=digest(
                [
                    catalog.protocol_hash(),
                    {f: sha((ROOT / f).read_bytes()) for f in PROTOCOL},
                ]
            ),
            overall=stats(self.entries),
            languages={
                lang: stats(g)
                for lang, g in group_rows(self.entries, "language").items()
            },
            cohorts={c: stats(g) for c, g in self.index().items()},
        )

    def check(self):
        actual = self.inventory()
        if json.loads(LOCK.read_text(encoding="utf8")) != actual:
            raise ValueError(
                "Frozen dataset or scoring protocol mismatch. Review before releasing a new version."
            )
        return actual
