"""Check a clean reconstruction in a different directory.
The 4 extra targets each have one configuration per filename. The entry ID contains
the absolute build path, so compare by filename only after checking the normalized
database, generated sources and assembly manifest.
"""

from pathlib import Path
import argparse
import json
from astcheck import save
from family import digest
from compare_exports import units
from verify_evidence import ensure, verify_table, hashed


def stable_rows(table):
    result = {}
    for key, row in table.items():
        ensure(
            row["entry"] == key and row["file"] not in result, "ambiguous repeat file"
        )
        result[row["file"]] = {k: v for k, v in row.items() if k != "entry"}
    return result


def summarize(first, second):
    a, b = [json.loads((p / "summary.json").read_bytes()) for p in (first, second)]
    ensure(
        a["environment"] == b["environment"]
        and a["plan_sha256"] == b["plan_sha256"]
        and a["projects"].keys() == b["projects"].keys(),
        "different builds",
    )
    rep = {
        "plan_sha256": a["plan_sha256"],
        "reference_sha256": hashed(first / "summary.json"),
        "projects": {},
    }
    for key, v in a["projects"].items():
        other = b["projects"][key]

        def clean(obj):
            return {k: r for k, r in obj.items() if k != "dump_seconds"}

        ensure(clean(v) == clean(other), "different measurements: " + key)
        path = key + ".csv"
        x, y = units(first / path), units(second / path)
        verify_table(x, v)
        verify_table(y, other)
        left, right = stable_rows(x), stable_rows(y)
        ensure(left == right, "different per-unit results: " + key)
        rep["projects"][key] = dict(
            matched=len(left),
            overlap_in_entry_ids=len(set(x) & set(y)),
            database_sha256=v["database_sha256"],
            repeat_csv_sha256=hashed(second / path),
            normalized_sha256=digest(right),
        )
    return rep


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("first", "second", "out"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    save(a.out, summarize(a.first, a.second))
