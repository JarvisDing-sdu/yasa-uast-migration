"""Record existing configuration metadata. No Checker is run or changed."""

from pathlib import Path
import argparse
import json
from family import ROOT, digest, dump, sha


def inventory():
    repo = ROOT.parents[2]
    resource = repo / "engine/resource"
    registry = resource / "checker/checker-config.json"
    names = {x["checkerId"] for x in json.loads(registry.read_bytes())}
    files = [
        resource / "example-rule-config" / ("rule_config_" + suffix + ".json")
        for suffix in ("c", "cpp", "c_family")
    ]
    files.append(repo / "engine/test/c-family/config/rule_config_xast_c.json")
    output = []
    for path in files:
        (record,) = json.loads(path.read_bytes())
        item = {
            "file": str(path.relative_to(repo)),
            "sha256": sha(path.read_bytes()),
            "ids": record["checkerIds"],
            "registered": all(n in names for n in record["checkerIds"]),
            "entry_counts": {
                k: sum(map(len, record[k].values())) for k in ("sources", "sinks")
            },
            "without_ids_sha256": digest(
                {k: v for k, v in record.items() if k != "checkerIds"}
            ),
        }
        output.append(item)
    return {
        "scope": "Configuration inventory only. Entry counts do not measure detection quality.",
        "registry_sha256": sha(registry.read_bytes()),
        "configurations": output,
        "example_contents_match": len({v["without_ids_sha256"] for v in output[:3]})
        == 1,
        "direct_inputs_to_value_score": [
            "rules.json",
            "expected.csv",
            "../yasa-c-extension/benchmark/value-flow/expected.csv",
        ],
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    dump(args.out, inventory())
