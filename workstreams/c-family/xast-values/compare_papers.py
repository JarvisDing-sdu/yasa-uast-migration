"""Compare two independently numbered editions in different native selection modes.

Only compare anonymous identities after verifying and decoding each paper. Persist
public IDs and digests, never the second private key or temporary absolute paths.
"""

import argparse
import csv
import json
from pathlib import Path
from astcheck import save, sha
from family import Bank, digest, ROOT
from shipping import decode
from verify_evidence import ensure


def output(folder, mapping):
    summary = json.loads((folder / "summary.json").read_bytes())
    with (folder / "functions.csv").open(encoding="utf8") as stream:
        entries = list(csv.DictReader(stream))
    ensure(
        len(entries) == len(mapping) and {r["fn"] for r in entries} == set(mapping),
        "incomplete answer identity",
    )
    bodies = {}
    for r in entries:
        name = r["fn"]
        ensure(
            Path(r["file"]).stem == name
            and r["location"] == r["args"] == r["returns"] == "True",
            "unexpected anonymous definition",
        )
        bodies[mapping[name]] = [int(r["nodes"]), r["shape_sha256"]]
    diagnostics = {}
    for r in json.loads((folder / "diagnostics.json").read_bytes()):
        name = r["file"]
        key = name if name.startswith("support/") else mapping[Path(name).stem]
        ensure(
            key not in diagnostics
            and r["status"] == "partial_conversion"
            and r["root"]
            and not r["syntax"]
            and not r["exit"],
            "invalid conversion record",
        )
        diagnostics[key] = r["diagnostics"]
    ensure(len(diagnostics) == summary["partial_units"], "partial count changed")
    return summary, bodies, diagnostics


def compare(bank, a, b, keys, grouped, base_group, records):
    left, right = [decode(bank, p) for p in keys]
    ensure(
        not (left.keys() & right.keys())
        and sorted(left.values()) == sorted(right.values()),
        "not a disjoint reissue",
    )
    first, fa, da = output(a, left)
    last, fb, db = output(b, right)
    expected = [first, last]
    base, group = [
        json.loads((folder / "summary.json").read_bytes())
        for folder in (base_group, grouped)
    ]
    for one, two in [expected, (base, group)]:
        ensure(
            one["dataset_sha256"] == two["dataset_sha256"] == bank.dataset,
            "mixed dataset",
        )
        ensure(
            one["environment"]["native"] == "required"
            and two["environment"]["native"] == "auto",
            "unexpected modes",
        )
        for key in ("engine", "uast", "extractor_sha256", "compiler", "node"):
            ensure(
                one["environment"][key] == two["environment"][key], "changed frontend"
            )
        for key in (
            "view",
            "units",
            "roots",
            "files",
            "checks",
            "good_checks",
            "partial_units",
            "conversion_reports",
            "syntax",
            "reasons",
            "issues",
        ):
            ensure(one[key] == two[key], "changed export result: " + key)
    grouped_data = (grouped / "functions.csv").read_bytes()
    ensure(
        grouped_data == (base_group / "functions.csv").read_bytes(),
        "grouped identities differ",
    )
    ensure(fa == fb and da == db, "renumbered question output differs")
    ensure(
        all(v[1] == records[k]["shape"] for k, v in fa.items()),
        "shape does not match projections",
    )
    return dict(
        scope="Function shape, location and conversion counts by public ID. No result prediction.",
        dataset_sha256=bank.dataset,
        id_sha256=[digest(sorted(names)) for names in (left, right)],
        grouped_csv_sha256=sha(grouped_data),
        unique_questions=len(fa),
        shapes_sha256=digest({k: v[1] for k, v in fa.items()}),
        diagnostics_sha256=digest(da),
        diagnostics_compared=len(da),
        grouped=group,
        exam=last,
    )


if __name__ == "__main__":
    from semantic_review import read_table

    p = argparse.ArgumentParser(description=__doc__)
    for name in ("original", "original_key", "new", "new_key", "grouped", "out"):
        p.add_argument(name, type=Path)
    p.add_argument("--reference", type=Path, default=ROOT / "evidence/trees/native")
    p.add_argument(
        "--projections", type=Path, default=ROOT / "evidence/projections/grouped.csv"
    )
    a = p.parse_args()
    bank = Bank.load()
    bank.check()
    report = compare(
        bank,
        a.original,
        a.new,
        [a.original_key, a.new_key],
        a.grouped,
        a.reference,
        read_table(a.projections),
    )
    save(a.out, report)
    print(
        report["unique_questions"],
        report["diagnostics_compared"],
        report["grouped"]["frontends"],
        report["exam"]["frontends"],
    )
