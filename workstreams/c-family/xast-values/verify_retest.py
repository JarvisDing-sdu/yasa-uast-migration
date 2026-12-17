"""Recount an export retest from its stored rows without building any projects."""

import argparse
from collections import Counter
import json
from pathlib import Path

from combined import inputs
from compare_exports import compare, units
from retry_sample import choose
from verify_evidence import E, ensure, hashed, verify_table


def read(path):
    return json.loads(path.read_bytes())


def ordered(rows):
    # Entry hashes include absolute paths. Use row order only after checking
    # the normalized compilation database, which includes every ordered flag.
    return dict(enumerate(rows.values()))


def check_boundaries(folder, tested):
    record = read(folder / "boundaries.json")
    original = read(E / "boundaries.json")
    ensure(record["base_spec_sha256"] == original["spec_sha256"], "changed probe set")
    names = set(original["backends"]["required"]["cases"])
    names.update({"stack_flag.cpp", "control_flag.cpp", "combined_flags.cpp"})
    for mode, route in (("required", "native"), ("auto", "native"), ("off", "cli")):
        run = record["backends"][mode]
        env = dict(tested, native=mode)
        if mode == "off":
            env["extractor_sha256"] = None
        ensure(run["environment"] == env, "mixed probe versions")
        ensure(set(run["cases"]) == names and run["total"] == len(names), "missing probes")
        for name, case in run["cases"].items():
            ensure(case["passed"] and case["exported"] and case["syntax"] == 0
                   and case["frontend"] == route
                   and case["actual_selected"] == int(case["expected_selected"]), name)


def summarize(folder):
    env = read(folder / "environment.json")
    tested = env["tested"]
    merged = env["merged"]
    ensure(not tested["engine"]["dirty"] and not tested["uast"]["dirty"], "dirty test")
    after_merge = dict(tested["engine"], head=merged["engine"]["head"])
    ensure(merged == dict(tested, engine=after_merge), "different merge inputs")
    check_boundaries(folder, tested)
    experiment = read(E / "experiment/combined/summary.json")
    ensure(env["engine_files"] == experiment["engine_files"], "different frontend")
    ensure(tested["extractor_sha256"] == env["engine_files"]["native/clang-extractor/build/yasa-clang-extractor"],
           "different extractor")
    baseline_delta, trial_delta = Counter(), Counter()
    statuses, auto, details = Counter(), Counter(), {}
    for group in ("projects", "heldout"):
        previous = read(E / group / "summary.json")
        native = read(folder / group / "summary.json")
        default = read(folder / (group + "-auto") / "summary.json")
        keys = set(previous["projects"])
        ensure(set(native["projects"]) == keys and set(default["projects"]) == keys - {"rocksdb"},
               "unexpected full-project scope")
        for report, mode in ((native, "required"), (default, "auto")):
            ensure(report["environment"] == dict(tested, native=mode), "mixed versions")
            plan = hashed(E.parent / "real" / (group + ".json"))
            ensure(report["plan_sha256"] == previous["plan_sha256"] == plan, "changed project plan")
        for key, result in native["projects"].items():
            old = previous["projects"][key]
            for field in ("target", "database_sha256", "other_languages", "generated"):
                ensure(old.get(field) == result.get(field), "changed build: " + key)
            table = folder / group / (key + ".csv")
            current = units(table)
            verify_table(current, result)
            ensure(hashed(table) == native["unit_sha256"][key], "changed unit table")
            before = units(E / group / table.name)
            trial = next(path for path in inputs(group, key) if path.exists())
            expected = experiment["plans"][group]["projects"][key]
            ensure(hashed(trial) == expected["unit_sha256"], "changed trial data")
            a = compare(ordered(before), ordered(current))
            b = compare(ordered(units(trial)), ordered(current))
            baseline_delta.update(a)
            trial_delta.update(b)
            statuses.update(result["states"])
            details[key] = dict(units=result["units"], roots=result["roots"],
                                versus_baseline=a, versus_experiment=b)
            if key in default["projects"]:
                # In this run the two independent CSVs were byte-identical.
                # Keep a single copy and check both digests and both summaries.
                ensure(default["unit_sha256"][key] == hashed(table), "different auto rows")
                other = default["projects"][key]
                ensure(dict(other, dump_seconds=result["dump_seconds"]) == result, "different auto results")
                auto.update(other["states"])

    sample = read(folder / "retry-sample.json")
    rocks = units(folder / "heldout/rocksdb.csv")
    ensure(sample["environment"] == dict(tested, native="auto"), "different sample engine")
    ensure(sample["database_sha256"] == read(folder / "heldout/summary.json")["projects"]["rocksdb"]["database_sha256"],
           "changed sample database")
    selection = choose(rocks, 2)
    ensure(sample["selection"] == selection, "changed sample selection")
    expected = {name: group for group, names in selection.items() for name in names}
    ensure(set(sample["results"]) == set(expected), "incomplete sample")
    routes = Counter()
    for name, outcome in sample["results"].items():
        row = outcome["unit"]
        ensure(outcome["baseline"] == expected[name] and rocks[row["entry"]]["file"] == row["file"] == name,
               "changed sample unit")
        ensure(row["root"] and row["exit"] == row["syntax"] == 0, "sample export failed")
        routes[row["frontend"]] += 1
    return dict(required=statuses, versus_baseline=baseline_delta, versus_experiment=trial_delta,
                auto_without_rocksdb=auto, rocksdb_auto_sample_only=routes, projects=details)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    result = summarize(folder)
    ensure(result == read(folder / "comparison.json"), "comparison does not match unit tables")
    print(json.dumps({k: v for k, v in result.items() if k != "projects"}, indent=2))
