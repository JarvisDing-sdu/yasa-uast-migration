"""C11/C++20 return-value assessment, with an executable finite-domain oracle."""

import argparse
import csv
import json
import platform
import sys
from pathlib import Path

from build import grouped, run_suite, verify
from family import Bank, RULES, VERSION, catalog, dump, runtime, sha
from grade import controls, markdown, select, submission
from shipping import export

FIELDS = ["id", "label", *[f"x{x}_k{k}" for x, k in catalog.DOMAIN], "evidence"]


def emit(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def write_reference(out, values):
    with out.open("x", encoding="utf8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(FIELDS)
        for key, v in sorted(values.items()):
            w.writerow(
                [
                    key,
                    "T" if runtime.classify(v) else "F",
                    *v,
                    json.dumps(runtime.witness(v), separators=(",", ":")),
                ]
            )


def read_reference(folder, bank):
    record = json.loads((folder / "verification.json").read_text(encoding="utf8"))
    csv_path = folder / "observations.csv"
    if record["release"] != bank.check() or record["observations_sha256"] != sha(
        csv_path.read_bytes()
    ):
        raise ValueError(
            "observation table has changed or references a different release"
        )
    values = {}
    with csv_path.open(encoding="utf8", newline="") as f:
        r = csv.reader(f, strict=True)
        if next(r, None) != FIELDS:
            raise ValueError("invalid observation header")
        for row in r:
            if len(row) != len(FIELDS) or row[0] in values:
                raise ValueError("invalid observation row")
            key, label = row[:2]
            v = list(map(int, row[2:-1]))
            if label != ("T" if runtime.classify(v) else "F") or runtime.witness(
                v
            ) != json.loads(row[-1]):
                raise ValueError("observation label or witness mismatch")
            values[key] = v
    checksum = verify(bank, values)
    matrix = RULES["audit"]
    expected = [
        (cc, cxx, opt)
        for cc, cxx in matrix["compilers"]
        for opt in matrix["optimization"]
    ]
    seen = [
        (*run["executables"], run["optimization"].removeprefix("-O"))
        for run in record["runs"]
    ]
    if (
        record["grid"] != [list(g) for g in catalog.DOMAIN]
        or record["orders"] != matrix["orders"]
        or record["controls"] != controls(bank, values)
    ):
        raise ValueError("reference grid, orders or control tests differ")
    builds = [
        dict(
            cohort=t.cohort,
            flags=list(t.flags),
            units=len(t.sources),
            symbols=len(t.names),
            evaluations=len(t.names) * len(catalog.DOMAIN) * len(matrix["orders"]),
        )
        for t in grouped(bank)
    ]
    if seen != expected or any(
        run["values_sha256"] != checksum
        or run["judgments"] != len(values)
        or run["extra"]
        or run["builds"] != builds
        or len(run["compilers"]) != 2
        for run in record["runs"]
    ):
        raise ValueError("incomplete verification matrix or values differ")
    return values


def audit(bank, out, jobs):
    release = bank.check()
    out.mkdir(parents=True, exist_ok=False)
    matrix = RULES["audit"]
    ref = None
    runs = []
    for cc, cxx in matrix["compilers"]:
        for opt in matrix["optimization"]:
            observations, info = run_suite(bank, grouped(bank), cc, cxx, opt, jobs, ref)
            if ref is None:
                ref = observations
            runs.append(dict(executables=[cc, cxx], **info))
            print(
                cc,
                cxx,
                "-O" + opt,
                info["judgments"],
                info["values_sha256"],
                flush=True,
            )
    table = out / "observations.csv"
    write_reference(table, ref)
    report = dict(
        release=release,
        platform=platform.system() + " " + platform.machine(),
        python=platform.python_version(),
        grid=catalog.DOMAIN,
        orders=matrix["orders"],
        runs=runs,
        observations_sha256=sha(table.read_bytes()),
        controls=controls(bank, ref),
    )
    dump(out / "verification.json", report)
    if read_reference(out, bank) != ref:
        raise ValueError("round trip failed")


def template(bank, language):
    w = csv.writer(sys.stdout, lineterminator="\n")
    w.writerow(RULES["prediction"]["columns"])
    w.writerows([key, ""] for key in sorted(catalog.expected(select(bank, language))))


def main():
    a = argparse.ArgumentParser(description=__doc__)
    sub = a.add_subparsers(dest="command", required=True)
    sub.add_parser(
        "check", help="Verify the frozen roster, support files and scoring protocol"
    )
    audit_p = sub.add_parser(
        "audit", help="Compile, execute and compare all 8 inputs, 3 orders and 4 builds"
    )
    audit_p.add_argument("out", type=Path)
    audit_p.add_argument("--jobs", type=int, default=4)
    verify_p = sub.add_parser("verify", help="Re-read a completed finite-domain proof")
    verify_p.add_argument("reference", type=Path)
    export_p = sub.add_parser(
        "export",
        help="Write, compile and verify both editions before creating archives",
    )
    export_p.add_argument("out", type=Path)
    export_p.add_argument("--reference", type=Path, required=True)
    export_p.add_argument("--jobs", type=int, default=4)
    t = sub.add_parser("template", help="Public IDs for local experiments")
    s = sub.add_parser(
        "score", help="Grade an entire explicitly selected language or both languages"
    )
    s.add_argument("predictions", type=Path)
    s.add_argument("--key", type=Path)
    s.add_argument("--markdown", type=Path)
    for parser in (s, t):
        parser.add_argument("--language", choices=("all", "c", "cpp"), default="all")
    args = a.parse_args()
    if getattr(args, "jobs", 1) < 1:
        a.error("jobs must be positive")
    b = Bank.load()
    release = b.check()
    if args.command == "check":
        emit(release)
    elif args.command == "audit":
        audit(b, args.out.resolve(), args.jobs)
    elif args.command == "verify":
        values = read_reference(args.reference, b)
        emit(
            dict(
                version=VERSION, judgments=len(values), values_sha256=verify(b, values)
            )
        )
    elif args.command == "export":
        values = read_reference(args.reference, b)
        export(b, args.out.resolve(), args.jobs, values)
    elif args.command == "template":
        template(b, args.language)
    elif args.command == "score":
        r = submission(b, args.predictions, args.key, args.language)
        if args.markdown:
            with args.markdown.open("x", encoding="utf8") as f:
                f.write(markdown(r))
        emit(r)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, csv.Error, OSError, TypeError, RuntimeError) as exc:
        print("Assessment failed:", exc, file=sys.stderr)
        raise SystemExit(2)
