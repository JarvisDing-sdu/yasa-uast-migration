"""Grade all items in an explicit scope. Missing or invalid rows reject the run."""

from statistics import fmean
from family import VERSION, group_rows, source_link, scoring, sha, digest
from shipping import decode


def select(bank, lang):
    if lang == "all":
        return bank.entries
    if lang not in ("c", "cpp"):
        raise ValueError(f"unknown language {lang}")
    return group_rows(bank.entries, "language")[lang]


def item_mean(items):
    return {
        name: fmean(metrics[name] for metrics in items.values())
        for name in ("pair_rate", "accuracy", "recall", "specificity")
    }


def grade(bank, predictions, lang="all"):
    entries = select(bank, lang)
    report = scoring.score(entries, predictions)
    report.update(
        version=VERSION,
        dataset_sha256=bank.dataset,
        protocol_sha256=bank.inventory()["protocol_sha256"],
        scope=lang,
        items_macro_mean=item_mean(report["items"]),
    )

    def breakdown(column):
        groups = {}
        for name, rows in group_rows(entries, column).items():
            sub = {k: v for k, v in predictions.items() if k.split(".")[0] in rows}
            base = scoring.score(rows, sub)
            groups[name] = dict(
                **base["overall"],
                splits=base["splits"],
                axes=base["axes"],
                items_macro_mean=item_mean(base["items"]),
            )
        return groups

    report["languages"] = breakdown("language")
    report["cohorts"] = breakdown("cohort")
    for error in report["errors"]:
        row = entries[error["id"].split(".")[0]]
        error.update(
            source=source_link(row),
            language=row["language"],
            split=row["split"],
            level=row["level"],
        )
    return report


def submission(bank, path, keyfile=None, language="all"):
    mapping = decode(bank, keyfile) if keyfile else None
    predictions = scoring.load_predictions(path, mapping)
    r = grade(bank, predictions, language)
    r.update(
        prediction_sha256=sha(path.read_bytes()),
        exam_id_sha256=digest(sorted(mapping)) if mapping else None,
    )
    return r


def markdown(report):
    def pct(v):
        return f"{v:.2%}" if v is not None else "未定义"

    lines = [
        "# C 和 C++ 返回值依赖评测",
        "",
        f"题库版本 \x60{report['version']}\x60，判定范围 \x60{report['scope']}\x60。每个场景要求两道题均正确。",
        "",
        "| 范围 | 场景通过 | 精确率 | 召回率 | F1 | 判定正确率 | TP / FP / FN / TN |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    rows = [("全部", report["overall"])]
    for field in ["languages", "cohorts", "splits", "axes", "levels", "groups"]:
        rows.extend((f"{field} · {k}", v) for k, v in report[field].items())
    for label, v in rows:
        cells = " | ".join(pct(v[k]) for k in ["precision", "recall", "F1", "accuracy"])
        counts = " / ".join(str(v[k]) for k in ["TP", "FP", "FN", "TN"])
        lines.append(
            f"| {label} | {v['pairs_passed']}/{v['pairs']} | {cells} | {counts} |"
        )
    lines += ["", "## 逐题差异", ""]
    for err in report["errors"]:
        expected = "T" if err["expected"] else "F"
        actual = "T" if err["actual"] else "F"
        lines.append(
            f"- {err['kind']} \x60{err['id']}\x60 {err['scene']}，应为 {expected}，实际 {actual}。源文件 \x60{err['source']}\x60。"
        )
    if not report["errors"]:
        lines.append("所有题目均与参考结果一致。")
    lines += [
        "",
        f"题库摘要 \x60{report['dataset_sha256']}\x60。",
        f"提交摘要 \x60{report['prediction_sha256']}\x60。",
    ]
    return "\n".join(lines) + "\n"


def controls(bank, values):
    """Known answers exercise the scoring contract. None is a scanner result."""
    truth = bank.truth()
    tests = {
        "all_T": dict.fromkeys(truth, True),
        "all_F": dict.fromkeys(truth, False),
        "first_in_each_pair": {k: k.endswith(".a") for k in truth},
        "only_k0": {k: len(set(v[:4])) > 1 for k, v in values.items()},
        "mix_k": {k: len(set(v)) > 1 for k, v in values.items()},
        "answers_replayed": truth,
        "answers_inverted": {k: not v for k, v in truth.items()},
    }
    result = {}
    for key, pred in tests.items():
        r = grade(bank, pred)
        result[key] = dict(
            overall=r["overall"],
            languages={
                k: dict(
                    pairs_passed=g["pairs_passed"],
                    pairs=g["pairs"],
                    FP=g["FP"],
                    FN=g["FN"],
                )
                for k, g in r["languages"].items()
            },
        )
    return result
