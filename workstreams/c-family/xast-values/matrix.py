"""Derive review indices and diagnostic overlap, keeping score and export separate."""

import argparse
import csv
import io
import json
import heldout
from collections import Counter
from family import Bank, source_link, symbol
from projects import PROJECTS
from verify_evidence import E, ensure, get


def grid_bytes(rows):
    stream = io.StringIO(newline="")
    w = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return stream.getvalue().encode()


def index(b, affected):
    rows = []
    for key, r in b.entries.items():

        def state(side):
            diag = affected.get(key + "." + side)
            if not diag:
                return "clear"
            if diag["additional"]:
                return "increased"
            if diag["removed"]:
                return "decreased"
            return "unchanged"

        rows.append(
            dict(
                language=r["language"],
                cohort=r["cohort"],
                item=b.units[r["item"]].title,
                scene=r["scene"],
                level=r["level"],
                split=r["split"],
                pair=key,
                positive=r["positive"],
                file=source_link(r),
                a=symbol(key + ".a"),
                b=symbol(key + ".b"),
                macro_mode=key.partition("@")[2],
                diagnostic_a=state("a"),
                diagnostic_b=state("b"),
            )
        )
    return rows


def study():
    specs = PROJECTS | json.loads(heldout.PLAN.read_bytes())
    first = get("projects/summary")["projects"]
    extra = get("heldout/summary")["projects"]
    base = first | extra
    groups = get("experiment/combined/summary")["plans"]
    trial = groups["projects"]["projects"] | groups["heldout"]["projects"]
    ensure(base.keys() == specs.keys() == trial.keys(), "project scope changed")
    return specs, base, trial


def projects_table():
    specs, base, experiment = study()
    rows = []
    for key, info in specs.items():
        raw = base[key]
        other = experiment[key]
        prefix = "" if key in PROJECTS else "heldout/"
        candidate = other["export"]
        rows.append(
            dict(
                key=key,
                name=info["project"],
                stage="initial" if key in PROJECTS else "additional",
                language=info["language"],
                target=info["target"],
                version=info["ref"],
                repo="https://github.com/" + info["repo"],
                files=raw["files"],
                units=raw["units"],
                baseline_roots=raw["roots"],
                baseline_partial=raw["partial_units"],
                baseline_failures=raw["units"] - raw["roots"],
                recovered=other["comparison"].get("recovered", 0),
                candidate_roots=candidate["roots"],
                candidate_partial=candidate["partial_units"],
                candidate_diagnostics=candidate["conversion_reports"],
                api_tests=len(get(prefix + "api")["projects"][key]["labels"]),
            )
        )
    return rows


def reason_map():
    specs, base, experimental = study()
    suites = get("trees/native/summary")["by_language"]
    contexts = get("cpp-contexts")["backends"]["required"]
    findings = get("trees/native/diagnostics")
    lvalues = get("lvalues")["backends"]["required"]
    rows = []
    for lang, ext in [("C", "c"), ("C++", "cpp")]:
        raw = Counter()
        covered = Counter()
        projects = {}
        incidence = Counter()
        for key, info in specs.items():
            if info["language"] != lang:
                continue
            raw.update(base[key]["reasons"])
            candidate = experimental[key]["export"]
            covered.update(candidate["reasons"])
            incidence.update(candidate["affected_units"])
            for reason in candidate["reasons"]:
                projects.setdefault(reason, []).append(key)
        for reason, count in covered.most_common():
            match = suites[ext]["reasons"].get(reason, 0)
            control = (
                contexts["summary"]["reasons"].get(reason, 0) if ext == "cpp" else 0
            )
            extra = lvalues["summary"]["reasons"].get(reason, 0) if ext == "cpp" else 0
            example = next(
                (
                    i["file"]
                    for i in findings
                    if i["language"] == ext and reason in i["diagnostics"]
                ),
                "",
            )
            probe = (
                next(
                    (
                        key
                        for key, v in (
                            contexts["conversions"] | lvalues["conversions"]
                        ).items()
                        if reason in v
                    ),
                    "",
                )
                if ext == "cpp"
                else ""
            )
            rows.append(
                dict(
                    language=lang,
                    reason=reason,
                    projects=" ".join(projects[reason]),
                    target_count=len(projects[reason]),
                    baseline_reports=raw[reason],
                    candidate_reports=count,
                    candidate_units=incidence[reason],
                    suite_reports=match,
                    context_probe_reports=control,
                    followup_probe_reports=extra,
                    observed_in="suite"
                    if match
                    else "context_probe"
                    if control
                    else "followup_probe"
                    if extra
                    else "none",
                    example=example,
                    probe=probe,
                )
            )
    return rows


def priority(b, affected):
    hints = get("projections/detail")["grouped_hints"]
    result = []
    for k, r in b.entries.items():
        left, right = [
            affected.get(k + "." + side, {}).get("additional", {}) for side in "ab"
        ]
        note = hints.get(k, {})
        if not (left or right or note):
            continue
        tag = (
            "both"
            if note and (left or right)
            else "increment"
            if (left or right)
            else "binding"
        )
        result.append(
            dict(
                reason=tag,
                pair=k,
                language=r["language"],
                scene=r["scene"],
                file=source_link(r),
                a=symbol(k + ".a"),
                b=symbol(k + ".b"),
                additional_a=sum(left.values()),
                additional_b=sum(right.values()),
                diagnostic_kinds=" ".join(sorted(set(left) | set(right))),
                binding_field=note.get("field", ""),
                view="dist/复核.html#question=" + k,
            )
        )
    return sorted(
        result,
        key=lambda r: (
            {"both": 0, "increment": 1, "binding": 2}[r["reason"]],
            -r["additional_a"] - r["additional_b"],
            r["pair"],
        ),
    )


def build_tables(b):
    stats = get("context/summary")
    ensure(
        stats["dataset_sha256"] == b.dataset
        and get("trees/native/summary")["dataset_sha256"] == b.dataset,
        "previous context or tree results",
    )
    affected = {r["id"]: r for r in get("context/affected")}
    return {
        "catalog.csv": grid_bytes(index(b, affected)),
        "review-priority.csv": grid_bytes(priority(b, affected)),
        "projects.csv": grid_bytes(projects_table()),
        "diagnostic-overlap.csv": grid_bytes(reason_map()),
    }


def check_generated(b):
    for name, data in build_tables(b).items():
        ensure((E / name).read_bytes() == data, f"outdated {name}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    b = Bank.load()
    b.check()
    if args.check:
        check_generated(b)
    else:
        for name, data in build_tables(b).items():
            (E / name).write_bytes(data)
            print(name, len(data), "bytes")
