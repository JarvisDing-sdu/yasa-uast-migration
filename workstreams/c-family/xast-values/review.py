"""Build a self-contained, read-only reference with local reviewer annotations."""

import argparse
import json
from pathlib import Path
from assess import read_reference
from family import Bank, ROOT, source_link, support, symbol
from matrix import projects_table, reason_map, check_generated
from verify_evidence import E, get, ensure
from api_checks import API
import heldout

TEMPLATE = ROOT / "review.template.html"


def payload(b):
    values = read_reference(E, b)
    check_generated(b)
    diagnostics = {row["id"]: row for row in get("context/affected")}
    standards = get("standards")["standards"]
    hints = get("projections/detail")["grouped_hints"]
    rows = []
    pages = {}
    shared = {
        cohort: {n: p.read_text(encoding="utf8") for n, p in support(cohort).items()}
        for cohort in b.index()
    }
    for pair, r in b.entries.items():
        unit = b.units[r["item"]]
        item = r["item"]
        if item not in pages:
            pages[item] = dict(
                title=unit.title.split("->"),
                intro=unit.context,
                path=source_link(r),
                cohort=r["cohort"],
                standards=[
                    mode for mode, s in standards.items() if item in s["common_items"]
                ],
            )
        sides = []
        for side in "ab":
            key = pair + "." + side
            code = unit.functions[symbol(key)][1]
            diag = diagnostics.get(key, {})
            sides.append(
                dict(
                    code=code,
                    values=values[key],
                    truth=r["positive"] == side,
                    diag=diag.get("observed", {}),
                    control=diag.get("context", {}),
                    diff=diag.get("additional", {}),
                )
            )
        rows.append(
            dict(
                id=pair,
                lang=r["language"],
                page=item,
                scene=r["scene"],
                level=r["level"],
                split=r["split"],
                hint=hints.get(pair),
                examples=sides,
            )
        )
    # Begin with a small example where the evaluators can check the result by eye.
    rows.sort(
        key=lambda r: (
            r["lang"] != "cpp",
            r["page"] != "accuracy/binding/decomposition",
            r["page"],
        )
    )
    specs = json.loads(API.read_bytes()) | json.loads(heldout.API.read_bytes())
    projects = projects_table()
    calls = (
        get("clients")["backends"]["required"]["clients"]
        | get("heldout/clients")["backends"]["required"]["clients"]
    )
    for p in projects:
        key = p["key"]
        case = get("api" if p["stage"] == "initial" else "heldout/api")["projects"][key]
        data = specs[key]
        src = ROOT / case["file"]
        p.update(
            scans=calls[key]["calls"],
            code=src.read_text(encoding="utf8"),
            scenes=data["scenes"],
            formulas=data["expressions"],
            outputs=case["vectors"],
            truth=case["labels"],
            file=case["file"],
        )
    summary = get("trees/native/summary")
    controls = get("verification")["controls"]
    return dict(
        release=b.check(),
        rows=rows,
        pages=pages,
        shared=shared,
        projects=projects,
        coverage=reason_map(),
        context=get("context/summary")["languages"],
        portability={k: len(v["common_items"]) for k, v in standards.items()},
        trees={
            k: {f: r[f] for f in ("units", "partial_units", "conversion_reports")}
            for k, r in summary["by_language"].items()
        },
        controls={
            k: v["overall"] for k, v in controls.items() if not k.startswith("answers")
        },
    )


def render(b):
    template = TEMPLATE.read_text(encoding="utf8")
    ensure(template.count("%%DATA%%") == 1, "expected one data block")
    data = (
        json.dumps(payload(b), ensure_ascii=False, separators=(",", ":"))
        .replace("<", r"\u003c")
        .replace("&", r"\u0026")
    )
    return template.replace("%%DATA%%", data)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    html = render(Bank.load())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(html, encoding="utf8")
    print(args.out, len(html.encode()), "bytes")
