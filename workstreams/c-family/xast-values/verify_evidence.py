"""Recalculate release invariants from stored evidence, without an Engine or network."""

from collections import Counter
import argparse
import csv
from itertools import product
import json
from pathlib import Path
import re
from zipfile import ZipFile
from assess import read_reference
from family import (
    Bank,
    ROOT,
    RULES,
    VERSION,
    catalog,
    digest,
    sha,
    group_rows,
    source_link,
)
from shipping import texts
from stress import profiles
from portability import STANDARDS
from astcheck import totals
from compare_exports import units, compare
from diagnose import summarize
from api_checks import labels, API, GRID, DRIVER
from client_trees import ANCHORS, by_source
from projects import PLAN, PROJECTS
from cpp_contexts import specs
from boundaries import HEADER, SCENARIOS, EXTRAS

E = ROOT / "evidence"


def get(name):
    return json.loads((E / (name + ".json")).read_bytes())


def ensure(condition, message):
    if not condition:
        raise ValueError(message)


def hashed(p):
    return sha(p.read_bytes())


def audit_builds(b, values):
    checksum = digest(values)
    checks = get("verification")
    extra = get("stress")
    ensure(extra["dataset_sha256"] == b.dataset, "mixed stress release")
    ensure(list(extra["runs"]) == [p[0] for p in profiles()], "missing stress profile")
    probes = extra["jump_probe"]
    ensure(
        len(probes) == 10
        and {(p["variant"], p["opt"]) for p in probes}
        == set(product(("nonlocal", "volatile"), ("-O0", "-O1", "-O2", "-O3", "-Os"))),
        "incorrect jump probe matrix",
    )
    for p in probes:
        ensure(
            p["verified_judgments"] == 8
            and (
                (p["strict_ok"] and not p["warning"] and not p["recheck"])
                or (
                    not p["strict_ok"]
                    and p["variant"] == "nonlocal"
                    and p["warning"] == "-Wclobbered"
                    and p["recheck"] == ["-Wno-error=clobbered"]
                )
            ),
            "jump probe metadata changed",
        )
    for name, _, _, opt, flags in profiles():
        run = extra["runs"][name]
        expected = list(flags)
        if name == "gcc-signed" and any(
            not p["strict_ok"] and p["opt"] == "-O1" for p in probes
        ):
            expected += ["-Wno-error=clobbered"]
        ensure(
            run["optimization"] == "-O" + opt
            and run["extra"] == expected
            and run["builds"] == checks["runs"][0]["builds"],
            "wrong stress profile " + name,
        )
        ensure(
            run["values_sha256"] == checksum and run["judgments"] == len(values),
            "wrong return values in " + name,
        )
    delivery = get("delivery")
    ensure(
        delivery["dataset_sha256"] == b.dataset
        and delivery["protocol_sha256"] == b.inventory()["protocol_sha256"]
        and delivery["version"] == VERSION,
        "delivery from different release",
    )
    ensure(
        [r["view"] for r in delivery["runs"]] == ["exam", "exam", "review", "review"],
        "expected both editions twice",
    )
    for i, r in enumerate(delivery["runs"]):
        ensure(
            r["compilers"] == checks["runs"][2 * (i % 2)]["compilers"]
            and r["optimization"] == "-O0",
            "incorrect delivery build",
        )
        ensure(
            r["values_sha256"] == checksum
            and r["judgments"] == len(values)
            and sum(t["symbols"] for t in r["builds"]) == len(values),
            "incorrect delivery result",
        )
    modes = get("standards")
    ensure(
        modes["dataset_sha256"] == b.dataset
        and set(modes["standards"]) == set(STANDARDS["c"] + STANDARDS["cpp"]),
        "incorrect compatibility matrix",
    )
    for lang, rows in group_rows(b.entries, "language").items():
        field = set(r["item"] for r in rows.values())
        for mode in STANDARDS[lang]:
            data = modes["standards"][mode]
            ensure(
                data["language"] == lang and data["items"] == len(field),
                "bad standard scope",
            )
            common = field.copy()
            ensure(
                set(data["compilers"])
                == ({"clang", "gcc"} if lang == "c" else {"clang++", "g++"}),
                "expected two compilers",
            )
            for r in data["compilers"].values():
                excluded = set(r["excluded"])
                ensure(excluded <= field, "foreign item excluded")
                keep = field - excluded
                subset = {
                    k: values[k]
                    for k in catalog.expected(rows)
                    if rows[k.split(".")[0]]["item"] in keep
                }
                ensure(
                    r["verified_items"] == len(keep)
                    and r["verified_judgments"] == len(subset)
                    and r["values_sha256"] == digest(subset),
                    "standard result differs " + mode,
                )
                common &= keep
            ensure(
                sorted(common) == data["common_items"],
                "incorrect common denominator " + mode,
            )


def audit_editions(b, folder):
    from shipping import decode

    decode(b, folder / "key.json")
    key = json.loads((folder / "key.json").read_bytes())
    exam, review, _ = texts(b, key["seed"])
    delivery = json.loads((folder / "verification.json").read_bytes())
    ensure(
        delivery["protocol_sha256"] == b.check()["protocol_sha256"]
        and delivery["dataset_sha256"] == b.dataset,
        "incorrect key and edition",
    )
    for tag, files in [("exam", exam), ("review", review)]:
        name = folder / (tag + ".zip")
        ensure(hashed(name) == delivery[tag + "_sha256"], "archive digest changed")
        with ZipFile(name) as z:
            ensure(sorted(z.namelist()) == sorted(files), "changed members in " + tag)
            expected = {k: sha(v.encode()) for k, v in files.items()}
            ensure(
                expected == {k: sha(z.read(k)) for k in z.namelist()}
                and digest(expected) == key[tag + "_sha256"],
                "archive mismatch " + tag,
            )
    listed = {
        n: h
        for h, n in (
            line.split("  ")
            for line in (folder / "SHA256SUMS").read_text().splitlines()
        )
    }
    ensure(
        set(listed) == {"exam.zip", "review.zip", "key.json", "verification.json"}
        and all(hashed(folder / n) == h for n, h in listed.items()),
        "delivery checksums do not match",
    )


def audit_trees(b):
    native = get("trees/native/summary")
    for name, frontend in [("native", "native"), ("cli", "cli"), ("exam", "native")]:
        report = get("trees/" + name + "/summary")
        ensure(
            report["dataset_sha256"] == b.dataset and report["rules"] == VERSION,
            "other dataset in " + name,
        )
        ensure(
            report["syntax"] == report["missing_syntax_counts"] == 0
            and report["roots"] == report["units"]
            and not report["failures"]
            and not report["skipped_symbols"]
            and not report["issues"],
            "tree incomplete: " + name,
        )
        ensure(
            report["checks"] == report["good_checks"] == report["expected_checks"]
            and report["required_symbols"] == report["observed_symbols"],
            "structural checks: " + name,
        )
        ensure(
            report["frontends"] == {frontend: report["units"]}, "unexpected frontend"
        )
        ensure(
            report["environment"]["engine"]
            == get("projects/summary")["environment"]["engine"]
            and report["environment"]["uast"]
            == get("projects/summary")["environment"]["uast"],
            "different workspace",
        )
        for field in ("files", "units", "roots", "partial_units", "conversion_reports"):
            ensure(
                report[field] == sum(t[field] for t in report["by_language"].values()),
                "tree total " + field,
            )
        if name == "exam":
            ensure(
                report["checks"] == report["observed_symbols"] == len(b.truth()),
                "wrong exam scope",
            )
            continue
        ensure(
            report["required_symbols"] == b.inventory()["overall"]["symbols"],
            "incorrect grouped symbol count",
        )
        ensure(
            sorted(report["macro_returns"]) == [["k", "x"], ["x", "k"]],
            "wrong macro expansion",
        )
        with (E / "trees" / name / "functions.csv").open() as table:
            rows = list(csv.DictReader(table))
        ensure(
            len(rows) == report["checks"]
            and all(
                r["location"] == r["args"] == r["returns"] == "True"
                and int(r["nodes"]) > 0
                and re.fullmatch("[0-9a-f]{64}", r["shape_sha256"])
                for r in rows
            ),
            "invalid function records",
        )
        issues = get("trees/" + name + "/diagnostics")
        ensure(
            len(issues) == report["partial_units"]
            and all(
                t["status"] == "partial_conversion" and t["diagnostics"] for t in issues
            ),
            "diagnostic counts",
        )
        counts = Counter()
        for row in issues:
            counts.update(row["diagnostics"])
        ensure(
            dict(counts) == report["reasons"]
            and sum(counts.values()) == report["conversion_reports"],
            "diagnostic report mismatch",
        )
        if name == "cli":
            ensure(
                native["reasons"] == report["reasons"]
                and (E / "trees/native/functions.csv").read_bytes()
                == (E / "trees/cli/functions.csv").read_bytes(),
                "backend shape mismatch",
            )
    affected = get("context/affected")
    stats = get("context/summary")
    ensure(
        stats["dataset_sha256"] == b.dataset
        and stats["controls"]["roots"] == stats["controls"]["units"]
        and not stats["controls"]["failures"],
        "bad diagnostics control group",
    )
    rows = {r["id"]: r for r in affected}
    ensure(
        len(rows) == len(affected) and rows.keys() <= b.truth().keys(),
        "unknown diagnostic row",
    )
    all_rows = []
    for key in b.truth():
        row = b.entries[key.split(".")[0]]
        r = rows.get(
            key,
            dict(
                language=row["language"],
                observed={},
                context={},
                additional={},
                removed={},
            ),
        )
        if key in rows:
            ensure(
                r["language"] == row["language"]
                and r["source"] == source_link(row)
                and r["scene"] == row["scene"]
                and (r["observed"] or r["context"]),
                "mislabeled diagnostic row",
            )
        before = Counter(r["context"])
        after = Counter(r["observed"])
        ensure(
            dict(after - before) == r["additional"]
            and dict(before - after) == r["removed"],
            "incorrect diagnostic difference",
        )
        all_rows.append(r)
    ensure(summarize(all_rows) == stats["totals"], "wrong diagnostic scope")
    for lang in ["c", "cpp"]:
        ensure(
            summarize([r for r in all_rows if r["language"] == lang])
            == stats["languages"][lang],
            "wrong language breakdown",
        )
    exam = get("trees/exam/summary")
    ensure(
        stats["totals"]["partial"] + len(stats["support_diagnostics"])
        == exam["partial_units"],
        "support file counted as question",
    )
    diagnostic_counts = Counter()
    for r in all_rows:
        diagnostic_counts.update(r["observed"])
    for ds in stats["support_diagnostics"].values():
        diagnostic_counts.update(ds)
    ensure(
        dict(diagnostic_counts) == exam["reasons"],
        "diagnostics do not match exam export",
    )


def verify_table(rows, summary):
    typed = []
    for key, r in rows.items():
        ensure(
            re.fullmatch("[a-f0-9]{64}", key) and r["root"] in ("True", "False"),
            "bad compile unit",
        )
        diagnostics = json.loads(r["diagnostics"])
        ensure(
            all(type(v) is int and v > 0 for v in diagnostics.values()),
            "invalid diagnostic count",
        )
        if r["status"] == "failed":
            ensure(
                r["root"] == "False" and int(r["exit"]) and r["error"],
                "unreported failure",
            )
        else:
            ensure(
                r["status"]
                == ("partial_conversion" if diagnostics else "no_syntax_errors")
                and r["root"] == "True"
                and r["exit"] == "0"
                and r["syntax"] == "0"
                and r["frontend"] == "native",
                "invalid successful export",
            )
        typed.append(
            dict(
                r,
                error=r["error"] or None,
                frontend=r["frontend"] or "null",
                root=r["root"] == "True",
                diagnostics=diagnostics,
                syntax=int(r["syntax"]) if r["syntax"] else None,
            )
        )
    for field, value in totals(typed).items():
        ensure(summary[field] == value, "wrong project " + field)


def audit_projects():
    baseline = get("projects/summary")
    ensure(
        baseline["plan_sha256"] == hashed(PLAN)
        and set(baseline["projects"]) == set(PROJECTS),
        "changed project scope",
    )
    probes = get("experiment/boundaries")
    build = get("experiment/build")
    ensure(
        hashed(ROOT / "experiments/frontend.patch")
        == probes["patch_sha256"]
        == build["patch_sha256"],
        "different candidate patch",
    )
    for variant in ["control", "candidate"]:
        rep = get("experiment/" + variant + "/comparison")
        ensure(
            rep["engine_files"] == probes["engine_files"][variant]
            and rep["plan_sha256"] == baseline["plan_sha256"]
            and set(rep["projects"]) == set(PROJECTS)
            and hashed(E / "projects/summary.json") == rep["reference_sha256"],
            "wrong reference",
        )
        counts = Counter()
        for key, details in rep["projects"].items():
            original = E / "projects" / (key + ".csv")
            path = E / "experiment" / variant / (key + ".csv")
            if not path.exists():
                path = original
            ensure(rep["unit_sha256"][key] == hashed(path), "wrong bytes in " + key)
            source = baseline["projects"][key]
            ensure(
                source["database_sha256"] == details["export"]["database_sha256"]
                and source["target"]
                == details["export"]["target"]
                == PROJECTS[key]["target"],
                "different target or database",
            )
            a, z = units(original), units(path)
            verify_table(a, source)
            verify_table(z, details["export"])
            mapping = compare(a, z)
            ensure(mapping == details["comparison"], "unit changes do not add up")
            counts.update(mapping)
        ensure(dict(counts) == rep["counts"], "incorrect comparison summary")
        ensure(
            probes["repeat_box2d_unit_sha256"][variant] == rep["unit_sha256"]["box2d"],
            "unexpected repeated build result",
        )
    boundary = get("boundaries")
    ensure(
        probes["reference_sha256"] == hashed(E / "boundaries.json")
        and boundary["spec_sha256"]
        == sha(json.dumps([HEADER, SCENARIOS, EXTRAS], sort_keys=True).encode()),
        "different boundary cases",
    )
    for backend in ("required", "off"):
        info = boundary["backends"][backend]
        for run in (
            info["cases"],
            probes["candidate"][backend],
            probes["control"][backend],
        ):
            ensure(
                len(run) == info["total"] and run.keys() == info["cases"].keys(),
                "different boundary scopes",
            )
            for key, r in run.items():
                same = info["cases"][key]
                ensure(
                    (r["flags"], r["expected_selected"], r["bytes_nonblank"])
                    == (
                        same["flags"],
                        same["expected_selected"],
                        same["bytes_nonblank"],
                    ),
                    "different compiler probe",
                )
                ensure(
                    r["passed"]
                    == (
                        r["exported"]
                        and r["syntax"] == 0
                        and r["actual_selected"] == int(r["expected_selected"])
                        and not r["error"]
                    ),
                    "boundary result mismatch",
                )
        ensure(
            set(info["failed"])
            == {k for k, v in info["cases"].items() if not v["passed"]}
            == {k for k, v in probes["control"][backend].items() if not v["passed"]},
            "control differs from baseline",
        )
    context = get("cpp-contexts")
    cases = dict(specs())
    ensure(
        context["cases"] == cases and context["spec_sha256"] == digest(cases),
        "changed C++ probes",
    )
    grid = digest({key: r["expected"] for key, r in cases.items()})
    ensure(
        len(context["runtime"]) == 4
        and all(r["vectors_sha256"] == grid for r in context["runtime"].values()),
        "C++ context results",
    )
    for code in ("required", "off"):
        result = context["backends"][code]
        ensure(
            set(result["conversions"]) == set(cases)
            and result["summary"]["roots"] == len(cases),
            "C++ context coverage",
        )
        reasons = Counter()
        for diag in result["conversions"].values():
            reasons.update(diag)
        ensure(result["summary"]["reasons"] == dict(reasons), "C++ context diagnostics")


def audit_api(prefix="", plan=PLAN, spec=API, locations=ANCHORS):
    projects = json.loads(plan.read_bytes())
    anchors = json.loads(locations.read_bytes())
    expected = json.loads(spec.read_bytes())
    report = get(prefix + "api")
    clients = get(prefix + "clients")
    ensure(
        report["grid"] == [list(x) for x in GRID]
        and report["orders"] == RULES["audit"]["orders"],
        "wrong API grid",
    )
    ensure(
        clients["anchors_sha256"] == hashed(locations)
        and clients["plan_sha256"] == report["plan_sha256"] == hashed(plan)
        and report["expected_sha256"] == hashed(spec)
        and report["driver_sha256"] == sha(DRIVER.encode()),
        "API version mismatch",
    )
    ensure(
        set(anchors) == set(expected) == set(projects) == set(report["projects"]),
        "missing real API",
    )
    for key, config in expected.items():
        item = report["projects"][key]
        vectors = config["vectors"]
        expected_labels = labels(vectors)
        ensure(
            item["vectors"] == vectors
            and item["labels"] == expected_labels
            and item["sha256"] == hashed(ROOT / item["file"]),
            "wrong API result " + key,
        )
        cpp = projects[key]["language"] == "C++"
        matrix = list(
            product(("clang++", "g++") if cpp else ("clang", "gcc"), ("-O0", "-O2"))
        )
        ensure(
            [(r["compiler"], r["opt"]) for r in item["runs"]] == matrix,
            "missing driver build",
        )
        for r in item["runs"]:
            ensure(
                r["outputs"] == expected_labels
                and r["vectors_sha256"] == sha(json.dumps(vectors).encode()),
                "different vector",
            )
        _, calls, slots = by_source(
            (ROOT / item["file"]).read_text().splitlines(), anchors[key]
        )
        for backend in ("required", "off"):
            client = clients["backends"][backend]["clients"][key]
            ensure(
                client["passed"]
                and client["signature"]
                and client["sha256"] == item["sha256"],
                "API driver source mismatch",
            )
            for f, ref in [("calls", calls), ("outputs", slots)]:
                ensure(
                    Counter(tuple(t) for t in client[f])
                    == Counter(ref)
                    == Counter(tuple(t) for t in client["found_" + f]),
                    "driver locations differ " + key,
                )
        ensure(
            clients["backends"]["required"]["clients"][key]
            == clients["backends"]["off"]["clients"][key],
            "backend driver shape differs " + key,
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--package", type=Path)
    a = p.parse_args()
    b = Bank.load()
    values = read_reference(E, b)
    for fn, params in [
        (audit_builds, (b, values)),
        (audit_projects, ()),
        (audit_api, ()),
        (audit_trees, (b,)),
    ]:
        fn(*params)
        print(fn.__name__, "OK")
    if a.package:
        audit_editions(b, a.package)
        print("archives OK")


if __name__ == "__main__":
    main()
