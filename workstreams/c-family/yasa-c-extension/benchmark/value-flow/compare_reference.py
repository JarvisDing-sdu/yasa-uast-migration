"""Count scene descriptors in pinned Git revisions without executing any upstream code."""

import argparse
import json
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

from catalog import ROOT, read_catalog, sha

REVISION = "32a74f8dec9dcacfd99a9053ebd8b545a34e09c7"
MAIN = "d825758202b89066f48f4ff87d4d3539b944f513"
REFERENCE = (ROOT / "../../../../../benchmarks/xast-python").resolve()


def summarize(configs):
    counts = Counter(files=0, empty=0, items=0, accuracy=0, completeness=0, scenes=0)
    skipped = []
    for path, blob in configs:
        counts["files"] += 1
        if not blob.strip():
            counts["empty"] += 1
            continue
        axis = next(part for part in Path(path).parts if part in {"accuracy", "completeness"})
        try:
            data = json.loads(blob)
        except json.JSONDecodeError as exc:
            skipped.append(dict(path=path, line=exc.lineno))
            continue
        for group in data.values():
            for item in group:
                counts["items"] += 1
                for level in item["scene_levels"]:
                    for sc in level["scene_list"]:
                        if not sc["compose"]:
                            raise ValueError(f"no scene expression: {path}")
                        counts[axis] += 1
                        counts["scenes"] += 1
    return {**counts, "invalid_json": skipped}


def catalog_counts(revision, files):
    groups = defaultdict(list)
    digest = {}
    for path in sorted(files):
        groups[path.split("/")[0]].append((path, files[path]))
        digest[path] = sha(files[path].encode("utf8"))
    rows, units = read_catalog()
    axes = Counter(row["item"].split("/")[0] for row in rows.values())
    return dict(
        reference_commit=revision,
        metadata_sha256=sha(json.dumps(digest, sort_keys=True).encode()),
        reference={name: summarize(configs) for name, configs in groups.items()},
        local_c11_values=dict(items=len(units), scenes=len(rows), **axes),
    )


def comparison(repo, revision):
    def git(*args, data=None):
        return subprocess.check_output(["git", "-C", repo, *args], input=data)

    paths = git("ls-tree", "-r", "--name-only", revision).decode().splitlines()
    names = [p for p in paths if p.startswith("sast-") and p.endswith("/config.json")]
    raw = git("cat-file", "--batch", data="".join(f"{revision}:{p}\n" for p in names).encode())
    files = {}
    for p in names:
        header, _, raw = raw.partition(b"\n")
        length = int(header.split()[-1])
        files[p] = raw[:length].decode("utf8")
        raw = raw[length + 1 :]
    return catalog_counts(revision, files)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--repo", type=Path, default=REFERENCE)
    cli.add_argument("--snapshot", choices=("local", "main"), default="local")
    args = cli.parse_args()
    print(
        json.dumps(comparison(args.repo, MAIN if args.snapshot == "main" else REVISION), indent=2)
    )
