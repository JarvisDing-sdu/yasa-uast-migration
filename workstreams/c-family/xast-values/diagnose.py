"""Compare each split exercise with its own preamble and a neutral return."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
import shutil
import tempfile
from astcheck import LLVM, run, save, totals
from family import Bank, RULES, digest, source_link
from shipping import check_view, decode


def reference_contexts(src, refs, tmp):
    include = tmp / "support"
    shutil.copytree(src / "support", include)
    (tmp / "src").mkdir()
    db = {}
    groups = {}
    for key, info in refs.items():
        rel, fn = info["exam"]
        text = (src / rel).read_text(encoding="utf8")
        prefix, sep, _ = text.partition("int " + fn + "(")
        if not sep:
            raise ValueError(f"bad exam declaration {key}")
        lang = info["lang"]
        id_ = digest([lang, prefix])[:24]
        name = "control_" + id_
        f = tmp / "src" / (name + "." + lang)
        groups[key] = f.name
        if f in db:
            continue
        f.write_text(
            prefix + f"int {name}(int x, int k) {{ return x+k; }}\n", encoding="utf8"
        )
        cc = LLVM / ("clang++" if lang == "cpp" else "clang")
        db[f] = dict(
            directory=str(tmp),
            file=str(f),
            arguments=[
                str(cc),
                "-std=" + RULES["standards"][lang],
                "-I",
                str(include),
                "-c",
                str(f),
            ],
        )
    return list(db.values()), groups


def counters(results):
    return Counter({k: v for k, v in results.items() if v})


def summarize(rows):
    # One *unit* can emit multiple reports. Count affected questions independently.
    total = Counter()
    affected = Counter()
    for r in rows:
        total.update(r["additional"])
        affected.update(r["additional"].keys())
    return dict(
        judgments=len(rows),
        partial=sum(bool(r["observed"]) for r in rows),
        with_context_reports=sum(bool(r["context"]) for r in rows),
        increased=sum(bool(r["additional"]) for r in rows),
        unchanged_partial=sum(
            bool(r["observed"]) and r["observed"] == r["context"] for r in rows
        ),
        decreased=sum(bool(r["removed"]) for r in rows),
        increased_reports=sum(total.values()),
        by_reason=dict(total.most_common()),
        affected_by_reason=dict(affected.most_common()),
    )


def audit(bank, src, trees, dest):
    refs = check_view(bank, src, "exam")
    summary = json.loads((trees / "summary.json").read_text(encoding="utf8"))
    if (
        summary["view"] != "anonymous"
        or summary["dataset_sha256"] != bank.dataset
        or summary["environment"]["native"] != "required"
        or summary["issues"]
        or summary["syntax"]
        or summary["units"] != summary["roots"]
        or summary["good_checks"] != len(refs)
    ):
        raise ValueError("incomplete or mismatched anonymous run")
    identities = decode(bank, src.parent / "key.json")
    with (trees / "functions.csv").open(encoding="utf8", newline="") as stream:
        observed = [r["fn"] for r in csv.DictReader(stream)]
        if len(observed) != len(refs) or set(identities) != set(observed):
            raise ValueError("wrong key for structural run")
    partial = json.loads((trees / "diagnostics.json").read_text(encoding="utf8"))
    if len(partial) != summary["partial_units"]:
        raise ValueError("wrong partial unit count")
    cases = {}
    dependencies = {}
    for r in partial:
        rel = Path(r["file"])
        if rel.parts[0] == "support":
            dependencies[rel.name] = r["diagnostics"]
        elif rel.stem in identities and r["root"] and not r["syntax"]:
            key = identities[rel.stem]
            if key in cases:
                raise ValueError("repeated participant file")
            cases[key] = r["diagnostics"]
        else:
            raise ValueError(f"unexpected result {rel}")
    with tempfile.TemporaryDirectory(prefix="vf-controls-") as t:
        tmp = Path(t)
        db, index = reference_contexts(src, refs, tmp)
        controls, _ = run(db, tmp, tmp, batch=24)
    base = {Path(r["file"]).name: r["diagnostics"] for r in controls}
    if any(not r["root"] or r["syntax"] or r["exit"] for r in controls):
        raise ValueError("missing control")
    rows = []
    for key in sorted(refs):
        row = bank.entries[key.split(".")[0]]
        original = counters(cases.get(key, {}))
        reference = counters(base[index[key]])
        rows.append(
            dict(
                id=key,
                language=row["language"],
                source=source_link(row),
                scene=row["scene"],
                observed=dict(original),
                context=dict(reference),
                additional=dict(original - reference),
                removed=dict(reference - original),
            )
        )
    report = dict(
        scope="Differences in diagnostic counts against a neutral body with the same includes",
        dataset_sha256=bank.dataset,
        controls=totals(controls),
        support_diagnostics=dependencies,
        totals=summarize(rows),
        languages={
            lang: summarize([r for r in rows if r["language"] == lang])
            for lang in ("c", "cpp")
        },
    )
    dest.mkdir(exist_ok=False, parents=True)
    save(dest / "summary.json", report)
    save(dest / "affected.json", [r for r in rows if r["observed"] or r["context"]])
    print(report["totals"])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("exam", type=Path)
    p.add_argument("trees", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    bank = Bank.load()
    bank.check()
    audit(bank, args.exam, args.trees, args.out)


if __name__ == "__main__":
    main()
