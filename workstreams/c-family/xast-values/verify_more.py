"""Offline integrity and consistency checks for the extended observations."""

from collections import Counter
import json
from pathlib import Path
from api_checks import API, GRID
from astcheck import ROOT
from compare_exports import units, compare
from family import digest, Bank
import heldout
from integer_cases import DRIVER, inputs as integer_inputs
from retry_sample import choose, stratum
from semantic_review import read_table, validate, SYNTHETIC
from verify_evidence import E, get, ensure, hashed, verify_table, audit_api


# Intentionally explicit. These expressions are the human-readable descriptions
# of the API oracle. No expression from a data file is evaluated as code.
def evaluate(expression, x, k):
    return {
        "0": 0,
        "1": 1,
        "2": 2,
        "3": 3,
        "8": 8,
        "x": x,
        "k": k,
        "x+k": x + k,
        "x+k+2": x + k + 2,
        "x+k+8": x + k + 8,
        "x+1": x + 1,
        "k+1": k + 1,
        "x+2": x + 2,
        "k+2": k + 2,
        "x+3": x + 3,
        "k+4": k + 4,
        "10k+x": 10 * k + x,
        "2+2x": 2 + 2 * x,
        "20+2k": 20 + 2 * k,
        "2x+k": 2 * x + k,
        "3k": 3 * k,
        "3x": 3 * x,
        "4(x+1)(k+1)": 4 * (x + 1) * (k + 1),
        "k=1": int(k == 1),
        "k=2": int(k == 2),
        "k>=2": int(k >= 2),
        "x=1": int(x == 1),
        "x=2": int(x == 2),
        "x>=2": int(x >= 2),
    }[expression]


def formulas():
    for meta in (API, heldout.API):
        for key, v in json.loads(meta.read_bytes()).items():
            observed = [[evaluate(s, x, k) for x, k in GRID] for s in v["expressions"]]
            ensure(observed == v["vectors"], "formula differs from API oracle: " + key)


def projections(b):
    folder = E / "projections"
    master = read_table(folder / "grouped.csv")
    extra = read_table(folder / "exam-delta.csv")
    ensure(extra.keys() <= master.keys(), "unknown question in delta")
    ensure(
        all(
            row["shape"] == master[k]["shape"] and row != master[k]
            for k, row in extra.items()
        ),
        "invalid projection delta",
    )
    detail = get("projections/detail")
    for name in ("native", "cli", "exam"):
        report = get("projections/" + name)
        observed = get("trees/" + name + "/summary")
        validate(b, master | extra if name == "exam" else master, report)
        for attr in (
            "units",
            "roots",
            "syntax",
            "frontends",
            "partial_units",
            "reasons",
        ):
            ensure(
                report["units"][attr] == observed[attr],
                "inconsistent UAST summary " + name,
            )
        ensure(
            report["environment"] == observed["environment"], "mixed parser versions"
        )
    expected = get("projections/native")["unresolved"]
    hints = detail["grouped_hints"]
    ensure(
        set(hints) == set(expected)
        and detail["same_canonical_typed_pairs"] == expected,
        "unexpected projection ties",
    )
    ensure(
        detail["hint_counts"] == dict(Counter(r["field"] for r in hints.values())),
        "incorrect hint counts",
    )
    ensure(set(detail["renamings"]) == extra.keys(), "incomplete rename ledger")
    for mapping in detail["renamings"].values():
        ensure(
            mapping
            and len(set(mapping.values())) == len(mapping)
            and all(
                SYNTHETIC.fullmatch(k) and SYNTHETIC.fullmatch(v)
                for k, v in mapping.items()
            ),
            "incorrect synthetic name mapping",
        )
    ensure(
        detail["anonymous_before_renaming_equal"] == len(master) - len(extra)
        and detail["anonymous_after_renaming_equal"]
        == detail["anonymous_shape_equal"]
        == detail["grouped_typed_equal"]
        == len(master),
        "incorrect renaming totals",
    )


def wide():
    r = get("integers")
    raw = {n: (value, code) for n, value, code in integer_inputs()}
    ensure(
        r["spec_sha256"] == digest([raw, DRIVER])
        and r["expected"] == {n: v for n, (v, _) in raw.items()}
        and r["runtime_builds"] == 2 * len(raw),
        "integer dataset",
    )
    ensure(set(r["modes"]) == {"required", "off", "auto"}, "integer modes")
    for mode, rows in r["modes"].items():
        ensure(rows.keys() == raw.keys(), "integer cases missing")
        for name, t in rows.items():
            if t["root"]:
                ensure(
                    t["syntax"] == 0
                    and not t["error"]
                    and t["status"]
                    == ("partial_conversion" if t["reports"] else "no_syntax_errors"),
                    "integer export status",
                )
            else:
                ensure(
                    mode == "required" and t["status"] == "failed" and t["error"],
                    "unexplained export failure",
                )
            if name.startswith("direct_"):
                ensure(
                    t["root"]
                    and t["literal"]["digits"] == raw[name][0]
                    and t["literal"]["exact"],
                    "wrong literal digits",
                )
            if mode == "auto":
                before = r["modes"]["required"][name]
                ensure(
                    t["frontend"] == ("native" if before["root"] else "cli-fallback")
                    and t["reports"] == r["modes"]["off"][name]["reports"],
                    "integer mode discrepancy",
                )


def reissue(b):
    r = get("reissue")
    a, z = r["retained"], r["independent"]
    ensure(
        r["dataset_sha256"] == b.dataset
        and r["common_anonymous_ids"] == 0
        and r["common_keys"] == len(b.truth()),
        "independent exam mismatch",
    )
    delivery = get("delivery")
    runs = [[d["view"], d["judgments"], d["values_sha256"]] for d in delivery["runs"]]
    ensure(a["runs"] == z["runs"] == runs, "reissue differs")
    ensure(
        a["id_sha256"] != z["id_sha256"]
        and a["exam_sha256"] != z["exam_sha256"]
        and a["review_sha256"] == z["review_sha256"],
        "unexpected release identity",
    )
    ensure(
        a["exam_sha256"] == delivery["exam_sha256"]
        and a["review_sha256"] == delivery["review_sha256"],
        "retained edition mismatch",
    )


def extra_projects():
    base = get("heldout/summary")
    roster = json.loads(heldout.PLAN.read_bytes())
    ensure(
        base["projects"].keys() == roster.keys()
        and base["plan_sha256"] == hashed(heldout.PLAN)
        and base["environment"] == get("projects/summary")["environment"],
        "different project group",
    )
    for k, r in base["projects"].items():
        tab = units(E / "heldout" / (k + ".csv"))
        verify_table(tab, r)
        ensure(r["target"] == roster[k]["target"], "wrong target: " + k)
        generated = sorted(
            t["file"] for t in tab.values() if t["file"].startswith("@build/")
        )
        ensure(generated == sorted(r.get("generated", [])), "missing generated unit")
        if x := r.get("other_languages"):
            ensure(
                x["target_objects"] == r["units"] + len(x["assembly_files"])
                and all(
                    Path(n).suffix in {".S", ".s", ".asm"} for n in x["assembly_files"]
                ),
                "wrong assembly scope",
            )
    flags = get("heldout/flags/comparison")
    after = units(E / "heldout/flags/onetbb.csv")
    verify_table(after, flags["export"])
    ensure(
        flags["comparison"] == compare(units(E / "heldout/onetbb.csv"), after)
        and flags["database_sha256"]
        == flags["export"]["database_sha256"]
        == base["projects"]["onetbb"]["database_sha256"],
        "oneTBB comparison",
    )
    ensure(
        flags["patch_sha256"] == hashed(ROOT / "experiments/heldout-flags.patch")
        and [
            name
            for name in flags["before"]
            if flags["before"][name] != flags["after"][name]
        ]
        == ["src/engine/parser/c-family/compiler-export-options.ts"],
        "oneTBB patch differs",
    )
    audit_api("heldout/", heldout.PLAN, heldout.API, heldout.ANCHORS)


def retries():
    t = get("heldout/retry-sample")
    before = units(E / "heldout/rocksdb.csv")
    by_file = {row["file"]: row for row in before.values()}
    ensure(
        t["selection"] == choose(before, t["per_group"])
        and {v for group in t["selection"].values() for v in group}
        == t["results"].keys(),
        "wrong retry sample",
    )
    ensure(
        t["database_sha256"]
        == get("heldout/summary")["projects"]["rocksdb"]["database_sha256"],
        "retry database changed",
    )
    for key, r in t["results"].items():
        unit = r["unit"]
        ensure(
            r["baseline"] == stratum(by_file[key])
            and unit["file"] == key
            and unit["entry"] == by_file[key]["entry"],
            "retry entry differs",
        )
        ensure(
            (
                unit["root"]
                and unit["exit"] == unit["syntax"] == 0
                and unit["frontend"] in {"native", "cli-fallback", "cli"}
            )
            or (not unit["root"] and unit["error"] and unit["exit"]),
            "retry missing outcome",
        )


def paired_runs():
    from combined import inputs

    r = get("experiment/combined/summary")
    ensure(
        set(r["plans"]) == {"projects", "heldout"}
        and r["probes"] == {"required": 42, "off": 42},
        "missing combined validation",
    )
    ensure(
        r["engine"] == get("projects/summary")["environment"]["engine"]
        and r["patches"]
        == {
            key: hashed(ROOT / "experiments" / key)
            for key in ("frontend.patch", "heldout-flags.patch")
        },
        "incorrect combined patches",
    )
    counts = Counter()
    for prefix, group in r["plans"].items():
        base = get(prefix + "/summary")
        ensure(
            group["projects"].keys() == base["projects"].keys()
            and group["reference_sha256"] == hashed(E / prefix / "summary.json")
            and group["plan_sha256"] == base["plan_sha256"],
            "wrong combined validation corpus",
        )
        for key, data in group["projects"].items():
            table = next(
                (
                    p
                    for p in [
                        *inputs(prefix, key),
                        E / "experiment/combined" / (key + ".csv"),
                    ]
                    if p.exists() and hashed(p) == data["unit_sha256"]
                ),
                None,
            )
            ensure(table is not None, "missing combined data " + key)
            after = units(table)
            verify_table(after, data["export"])
            ensure(
                data["export"]["database_sha256"]
                == base["projects"][key]["database_sha256"],
                "changed build",
            )
            actual = compare(units(E / prefix / (key + ".csv")), after)
            ensure(actual == data["comparison"], "wrong comparison " + key)
            counts.update(actual)
    ensure(r["counts"] == dict(counts), "wrong combined totals")
    extra = r["plans"]["heldout"]["projects"]["rocksdb"]
    first = get("experiment/combined/first-run")
    ensure(
        extra["recheck"]["first_summary_sha256"]
        == hashed(E / "experiment/combined/first-run.json")
        and all(
            extra["export"][field] == first[field]
            for field in [
                "units",
                "roots",
                "syntax",
                "partial_units",
                "conversion_reports",
            ]
        ),
        "combined export differs from first run",
    )


def repeats():
    from repeat_projects import stable_rows

    r = get("heldout/repeat")
    meta = get("heldout/summary")
    ensure(
        r["plan_sha256"] == meta["plan_sha256"]
        and r["reference_sha256"] == hashed(E / "heldout/summary.json")
        and r["projects"].keys() == meta["projects"].keys(),
        "independent fresh build plan",
    )
    for key, details in r["projects"].items():
        data = stable_rows(units(E / "heldout" / (key + ".csv")))
        ensure(
            len(data) == details["matched"]
            and details["normalized_sha256"] == digest(data)
            and details["database_sha256"] == meta["projects"][key]["database_sha256"],
            "repeat differs: " + key,
        )


def lvalues():
    from lvalue_cases import specs

    data = get("lvalues")
    cases = dict(specs())
    ensure(
        data["spec_sha256"] == digest(cases) and data["cases"] == cases,
        "different lvalue probes",
    )
    expected = {key: r["expected"] for key, r in cases.items()}
    ensure(
        len(data["runtime"]) == 4
        and all(
            t["vectors_sha256"] == digest(expected) for t in data["runtime"].values()
        ),
        "lvalue runtime mismatch",
    )
    for b in ("required", "off"):
        table = data["backends"][b]
        report = table["summary"]
        ensure(
            set(table["conversions"]) == set(cases)
            and report["roots"] == len(cases)
            and not report["failures"]
            and not report["syntax"],
            "lvalue outcomes",
        )
        counts = Counter()
        for rec in table["conversions"].values():
            counts.update(rec)
        ensure(
            dict(counts) == report["reasons"]
            and len([x for x in table["conversions"].values() if x])
            == report["partial_units"],
            "lvalue counts",
        )


def default_papers():
    report = get("trees/auto")
    keys = get("reissue")
    ensure(
        report["id_sha256"]
        == [keys[k]["id_sha256"] for k in ("retained", "independent")],
        "wrong anonymous releases",
    )
    diag = {r["id"]: r["observed"] for r in get("context/affected") if r["observed"]}
    diag.update(
        {
            "support/" + k: v
            for k, v in get("context/summary")["support_diagnostics"].items()
        }
    )
    ensure(
        len(diag) == report["diagnostics_compared"]
        and digest(diag) == report["diagnostics_sha256"],
        "wrong auto diagnostics",
    )
    table = read_table(E / "projections/grouped.csv")
    ensure(
        len(table) == report["unique_questions"]
        and digest({k: v["shape"] for k, v in table.items()})
        == report["shapes_sha256"],
        "auto shape mismatch",
    )
    ensure(
        report["grouped_csv_sha256"] == hashed(E / "trees/native/functions.csv"),
        "wrong auto grouped output",
    )
    for old, new in (("native", "grouped"), ("exam", "exam")):
        a = get("trees/" + old + "/summary")
        z = report[new]
        ensure(
            z["environment"]["native"] == "auto"
            and z["environment"]["engine"] == a["environment"]["engine"]
            and z["environment"]["extractor_sha256"]
            == a["environment"]["extractor_sha256"],
            "wrong automatic selection",
        )
        for name in [
            "dataset_sha256",
            "view",
            "units",
            "files",
            "roots",
            "frontends",
            "checks",
            "good_checks",
            "syntax",
            "conversion_reports",
            "partial_units",
            "reasons",
            "issues",
        ]:
            ensure(a[name] == z[name], "automatic selection differs: " + name)


def main():
    bank = Bank.load()
    bank.check()
    for check, args in [
        (formulas, ()),
        (projections, (bank,)),
        (wide, ()),
        (reissue, (bank,)),
        (extra_projects, ()),
        (retries, ()),
        (lvalues, ()),
        (repeats, ()),
        (default_papers, ()),
        (paired_runs, ()),
    ]:
        check(*args)
        print(check.__name__, "OK")


if __name__ == "__main__":
    main()
