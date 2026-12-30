"""Score complete ID-labelled predictions. Never infer F from a missing row."""

import csv
from collections import defaultdict

from catalog import VERSION, expected, fingerprint, protocol_hash


def load_predictions(path, mapping=None):
    out = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, strict=True)
        if next(reader, None) != ["id", "prediction"]:
            raise ValueError("expected id,prediction")
        for row in reader:
            if len(row) != 2 or row[1] not in ("T", "F") or not row[0]:
                raise ValueError(f"line {reader.line_num}: expected an ID and T or F")
            key, label = row
            if mapping is not None:
                if key not in mapping:
                    raise ValueError(f"unknown exam ID {key}")
                key = mapping[key]
            if key in out:
                raise ValueError(f"duplicate prediction: {key}")
            out[key] = label == "T"
    return out


def ratio(n, d):
    return n / d if d else None


def score(entries, predictions):
    truth = expected(entries)
    if truth.keys() != predictions.keys():
        missing = sorted(truth.keys() - predictions.keys())
        extra = sorted(predictions.keys() - truth.keys())
        raise ValueError(f"missing {len(missing)} {missing[:5]}, extra {len(extra)} {extra[:5]}")
    if not all(type(v) is bool for v in predictions.values()):
        raise ValueError("predictions must be booleans")

    def summary(pairs):
        keys = [p + "." + s for p in pairs for s in "ab"]
        tp = sum(truth[i] and predictions[i] for i in keys)
        fp = sum(not truth[i] and predictions[i] for i in keys)
        fn = sum(truth[i] and not predictions[i] for i in keys)
        tn = len(keys) - tp - fp - fn
        correct = sum(
            all(predictions[p + "." + s] == truth[p + "." + s] for s in "ab") for p in pairs
        )
        return dict(
            TP=tp,
            FP=fp,
            FN=fn,
            TN=tn,
            precision=ratio(tp, tp + fp),
            recall=ratio(tp, tp + fn),
            F1=ratio(2 * tp, 2 * tp + fp + fn),
            specificity=ratio(tn, tn + fp),
            accuracy=ratio(tp + tn, len(keys)),
            pairs_passed=correct,
            pairs=len(pairs),
            pair_rate=ratio(correct, len(pairs)),
        )

    def group_by(field):
        groups = defaultdict(list)
        for key, row in entries.items():
            group = row["item"].split("/")[0] if field == "axis" else row[field]
            groups[group].append(key)
        return {g: summary(groups[g]) for g in sorted(groups)}

    errors = []
    for key in sorted(truth):
        if truth[key] != predictions[key]:
            row = entries[key.split(".")[0]]
            errors.append(
                dict(
                    id=key,
                    expected=truth[key],
                    actual=predictions[key],
                    kind="FN" if truth[key] else "FP",
                    scene=row["scene"],
                    source="cases/" + row["item"] + ".c",
                )
            )

    return dict(
        version=VERSION,
        dataset_sha256=fingerprint(),
        protocol_sha256=protocol_hash(),
        assessment="return_value_dependence",
        overall=summary(entries),
        axes=group_by("axis"),
        groups=group_by("group"),
        levels=group_by("level"),
        splits=group_by("split"),
        items=group_by("item"),
        errors=errors,
    )


def markdown(report):
    def pct(value):
        return "未定义" if value is None else f"{value:.2%}"

    lines = [
        "# C11 返回值依赖评测",
        "",
        f"数据版本 `{report['version']}`，输入文件摘要 `{report['prediction_sha256']}`。",
        "",
        "按给定输入域内返回值是否变化计分。一个场景需要同时答对正反两项。",
        "",
        "| 范围 | 场景通过 | 精确率 | 召回率 | F1 | TP | FP | FN | TN |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for label, row in [("全部", report["overall"])] + [
        (k, v) for group in ("splits", "axes", "groups", "levels") for k, v in report[group].items()
    ]:
        lines.append(
            f"| {label} | {row['pairs_passed']}/{row['pairs']} | {pct(row['precision'])} | "
            f"{pct(row['recall'])} | {pct(row['F1'])} | {row['TP']} | {row['FP']} | {row['FN']} | {row['TN']} |"
        )
    lines.extend(["", "## 未通过项", ""])
    for error in report["errors"]:
        lines.append(f"- {error['kind']} {error['id']}　{error['scene']}　{error['source']}")
    if not report["errors"]:
        lines.append("全部判定项符合本版标签。")
    return "\n".join(lines) + "\n"
