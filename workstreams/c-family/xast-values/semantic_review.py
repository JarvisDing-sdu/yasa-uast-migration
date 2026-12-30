"""Reconcile three sets of grouped and anonymous function bodies from contrasts.py.

Only same-unit declaration differences are considered, never process-dependent
pointer values from separate compiler runs. The output contains no raw ASTs.
"""

from collections import Counter
from pathlib import Path
import argparse
import csv
import json
import re
import shutil

from astcheck import save
from client_trees import walk
from contrasts import project, record, summarize, GROUPS
from family import Bank, digest

VARIANTS = ("native", "cli", "exam")
SYNTHETIC = re.compile(r"<binding\.object\.\d+>")


def canonical(body):
    """Alpha-rename only generated structured-binding names in first-use order."""
    tree = project(body, True)
    aliases = {}
    for node in walk(tree):
        name = node.get("name")
        if (
            node.get("type") == "Identifier"
            and isinstance(name, str)
            and SYNTHETIC.fullmatch(name)
        ):
            node["name"] = aliases.setdefault(
                name, "<binding.object.%d>" % (len(aliases) + 1)
            )
    return tree, aliases


def external_refs(body):
    inner = {(n.get("_meta") or {}).get("clang", {}).get("id") for n in walk(body)}
    for n in walk(body):
        ref = (n.get("_meta") or {}).get("clangDeclarationId")
        if ref and ref not in inner and n.get("name") not in ("x", "k"):
            yield n.get("name", "?"), ref


def clue(a, b):
    """Return a lead for reviewing a pair in its ORIGINAL shared translation unit."""

    def identifiers(tree):
        return [
            n["name"]
            for n in walk(tree)
            if n.get("type") == "Identifier" and "name" in n
        ]

    def hints(tree, key):
        result = []
        for n in walk(tree):
            value = (n.get("_meta") or {}).get(key)
            if value is not None:
                if key == "typeArguments":
                    value = identifiers(value)
                elif key == "clangQualifiedMethod":
                    value = value["owner"]
                result.append(value)
        return result

    names = sorted(
        {
            n
            for (n, x), (m, y) in zip(external_refs(a), external_refs(b), strict=True)
            if n == m and x != y
        }
    )
    if names:
        return {"field": "clangDeclarationId", "names": names}
    for key in ["clangQualifiedMethod", "typeArguments", "clangOffsetOf"]:
        left, right = hints(a, key), hints(b, key)
        if left != right:
            return {"field": key, "left": left, "right": right}
    return {"field": "unresolved"}


def read_table(file):
    rows = {}
    with file.open(encoding="utf8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["id", *GROUPS[:-1]]:
            raise ValueError("invalid header")
        for row in reader:
            name = row.pop("id")
            if (
                name in rows
                or None in row
                or not all(re.fullmatch("[a-f0-9]{64}", v or "") for v in row.values())
            ):
                raise ValueError("duplicate row or malformed digest")
            rows[name] = row
    return rows


def validate(b, table, info):
    counts, status = summarize(b, table)
    if (
        info["dataset_sha256"] != b.dataset
        or info["judgments"] != len(table)
        or info["projection_sha256"] != digest(table)
        or info["counts"] != counts
        or info["unresolved"]
        != [k for k, v in status.items() if v == "same_projection"]
    ):
        raise ValueError("invalid projection summary")


def read(path):
    return json.loads(path.read_bytes())


def collect(b, diffs, raw, out):
    tables = {}
    info = {}
    for variant in VARIANTS:
        tables[variant] = read_table(diffs / variant / "projections.csv")
        info[variant] = read(diffs / variant / "summary.json")
        validate(b, tables[variant], info[variant])
    if tables["native"] != tables["cli"]:
        raise ValueError("different grouped backend results")
    same = {}
    delta = {}
    norm = {}

    def body(tag, k):
        return read(raw / tag / (k + ".json"))

    for k in sorted(b.truth()):
        trees = {tag: body(tag, k) for tag in VARIANTS}
        for tag, v in trees.items():
            if record({"body": v}) != tables[tag][k]:
                raise ValueError("body checksum mismatch: " + k)
        left, right = tables["native"][k], tables["exam"][k]
        a, names_a = canonical(trees["native"])
        z, names_z = canonical(trees["exam"])
        if left["shape"] != right["shape"] or a != z:
            raise ValueError("unresolved difference after alpha renaming: " + k)
        norm[k] = digest(a)
        if left != right:
            if len(names_a) != len(names_z) or names_a == names_z:
                raise ValueError("expected a one-to-one renaming")
            delta[k] = right
            same[k] = dict(zip(names_a, names_z, strict=True))
    witnesses = {}
    for p in info["native"]["unresolved"]:
        if "@" in p:
            raise ValueError("requires grouped pairs in the same unit")
        notes = [
            clue(body(tag, p + ".a"), body(tag, p + ".b")) for tag in ["native", "cli"]
        ]
        if notes[0] != notes[1]:
            raise ValueError("different review hints: " + p)
        witnesses[p] = notes[0]
    report = {
        "scope": "Selected fields only, not evaluation of the functions.",
        "grouped_typed_equal": len(tables["native"]),
        "anonymous_shape_equal": len(norm),
        "anonymous_before_renaming_equal": len(norm) - len(delta),
        "anonymous_after_renaming_equal": len(norm),
        "canonical_typed_sha256": digest(norm),
        "same_canonical_typed_pairs": [
            p for p in b.entries if norm[p + ".a"] == norm[p + ".b"]
        ],
        "renamings": same,
        "grouped_hints": witnesses,
        "hint_counts": dict(Counter(r["field"] for r in witnesses.values())),
    }
    out.mkdir(exist_ok=False, parents=True)
    for tag in VARIANTS:
        save(out / (tag + ".json"), info[tag])
    shutil.copyfile(diffs / "native" / "projections.csv", out / "grouped.csv")
    with (out / "exam-delta.csv").open("x", encoding="utf8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["id", *GROUPS[:-1]])
        for k, v in delta.items():
            writer.writerow([k, *v.values()])
    save(out / "detail.json", report)
    print(
        "judgments",
        len(norm),
        "renamed",
        len(delta),
        "same pairs after renaming",
        len(report["same_canonical_typed_pairs"]),
        report["hint_counts"],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ["diffs", "raw", "out"]:
        p.add_argument(name, type=Path)
    a = p.parse_args()
    b = Bank.load()
    b.check()
    collect(b, a.diffs, a.raw, a.out)
