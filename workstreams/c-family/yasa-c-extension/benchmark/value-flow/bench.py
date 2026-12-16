#!/usr/bin/env python3
"""C11 finite-domain value dependence. Use 'audit' before distributing a release."""

import argparse
import csv
import json
import platform
import subprocess
import sys
from collections import Counter
from pathlib import Path

from catalog import DOMAIN, ROOT, dump, expected, inventory, read_catalog, sha
from delivery import decode, export
from runtime import FLAGS, MATRIX, classify, observe, validate, witness
from scoring import load_predictions, markdown, score

LOCK = ROOT / "release.json"


def check_release(entries, units, lock=LOCK):
    frozen = json.loads(lock.read_text(encoding="utf8"))
    if frozen != inventory(entries, units):
        raise ValueError(
            "catalog or source changed since release; review the diff before freezing a new version"
        )


def emit(data):
    print(json.dumps(data, ensure_ascii=False, indent=2))


def verify_matrix(entries, units, dest):
    dest.mkdir(parents=True, exist_ok=True)
    baseline = None
    evidence = inventory(entries, units)
    evidence.update(
        system=platform.system(),
        machine=platform.machine(),
        python=platform.python_version(),
        flags=FLAGS,
        inputs=DOMAIN,
        orders=["forward", "reverse", "rotate"],
        builds=[],
    )
    for cc, opt in MATRIX:
        version = subprocess.check_output([cc, "--version"], text=True).splitlines()[0]
        data = observe(entries, cc, opt)
        validate(entries, data, baseline)
        baseline = data
        digest = sha(json.dumps(data, sort_keys=True, separators=(",", ":")).encode())
        evidence["builds"].append(
            dict(
                compiler=version,
                optimization="-O" + opt,
                configurations=[0, 1],
                checked=len(data),
                values_sha256=digest,
            )
        )
        print(f"{cc} -O{opt}: {len(data)} labels verified", file=sys.stderr)
    results = dest / "observations.csv"
    with results.open("w", encoding="utf8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["id", "label", *[f"x{x}_k{k}" for x, k in DOMAIN], "witness_or_constants"])
        for key, values in sorted(baseline.items()):
            writer.writerow(
                [
                    key,
                    "T" if classify(values) else "F",
                    *values,
                    json.dumps(witness(values), separators=(",", ":")),
                ]
            )
    evidence["observations_sha256"] = sha(results.read_bytes())
    # These are scorer controls, never results from an analyzer.
    trials = {
        "always_T": dict.fromkeys(baseline, True),
        "always_F": dict.fromkeys(baseline, False),
        "only_k0": {k: len(set(v[:4])) > 1 for k, v in baseline.items()},
        "mix_k": {k: len(set(v)) > 1 for k, v in baseline.items()},
    }
    evidence["controls"] = {name: score(entries, pred)["overall"] for name, pred in trials.items()}
    evidence["levels"] = dict(Counter(r["level"] for r in entries.values()))
    evidence["groups"] = dict(Counter(r["group"] for r in entries.values()))
    dump(dest / "verification.json", evidence)
    return evidence


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    verify = commands.add_parser("verify", help="compile and exhaustively check one toolchain")
    verify.add_argument("--cc", default="clang")
    verify.add_argument("--opt", choices=["0", "2"], default="0")
    verify.add_argument("--observations", type=Path)
    audit = commands.add_parser("audit", help="repeat across Clang and GCC at -O0 and -O2")
    audit.add_argument("directory", type=Path)
    pack = commands.add_parser("export", help="compile and validate both delivery formats")
    pack.add_argument("directory", type=Path)
    pack.add_argument(
        "--cc", action="append", help="repeat to select compilers, default clang and gcc"
    )
    pack.add_argument("--seed", help="use only to reproduce a prior export; default is random")
    grade = commands.add_parser("score", help="score one complete CSV")
    grade.add_argument("csv", type=Path)
    grade.add_argument("--key", type=Path, help="exam key.json, omitted for canonical IDs")
    grade.add_argument("--markdown", type=Path, help="also write an error report")
    commands.add_parser("template", help="blank CSV with public IDs")
    commands.add_parser(
        "inventory", help="show a candidate snapshot without modifying release.json"
    )
    commands.add_parser("check", help="verify all case bindings and the release fingerprint")
    args = cli.parse_args()
    entries, units = read_catalog()
    if args.command == "inventory":
        emit(inventory(entries, units))
        return
    check_release(entries, units)
    if args.command == "check":
        emit(inventory(entries, units))
    elif args.command == "template":
        print("id,prediction")
        for key in expected(entries):
            print(key + ",")
    elif args.command == "score":
        mapping = decode(entries, args.key) if args.key else None
        report = score(entries, load_predictions(args.csv, mapping))
        report["prediction_sha256"] = sha(args.csv.read_bytes())
        if args.markdown:
            args.markdown.write_text(markdown(report), encoding="utf8")
        emit(report)
    elif args.command == "verify":
        raw = observe(entries, args.cc, args.opt)
        validate(entries, raw)
        if args.observations:
            dump(args.observations, raw)
        print(f"{args.cc} -O{args.opt}: {len(raw)} labels verified, {len(entries)} pairs")
    elif args.command == "audit":
        if args.directory.exists() and any(args.directory.iterdir()):
            raise ValueError("use an empty directory to avoid stale results")
        emit(verify_matrix(entries, units, args.directory))
    elif args.command == "export":
        export(args.directory, entries, units, args.seed, args.cc)
        print(f"Verified review and exam views, {2 * len(entries)} judgments each.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, csv.Error, KeyError, subprocess.SubprocessError) as exc:
        raise SystemExit(f"evaluation not completed: {str(exc)[:900]}") from exc
