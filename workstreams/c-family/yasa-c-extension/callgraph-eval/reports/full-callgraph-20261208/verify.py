"""Check both libuv callback sites against the registrations in the selected Linux build."""
import argparse
import gzip
import json
from pathlib import Path


def load(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as stream:
        return json.load(stream)


def inspect(report):
    graph = next(domain["graph"] for domain in report["domains"] if domain["domainId"] == "libuv")
    sites = {}
    for line, caller, suffix in [(122, "worker", "work"), (329, "uv__work_done", "done")]:
        known = {f"uv__{kind}_{suffix}" for kind in ["random", "queue", "fs", "getaddrinfo", "getnameinfo"]}
        observed = set()
        unresolved = False
        for edge in graph["edges"].values():
            loc = (edge.get("callSite") or {}).get("loc") or {}
            if not loc.get("sourcefile", "").endswith("/src/threadpool.c") or loc.get("start", {}).get("line") != line:
                continue
            source = graph["nodes"][edge["sourceNodeId"]].get("funcDef") or {}
            if source.get("name") != caller:
                continue
            target = graph["nodes"][edge["targetNodeId"]].get("funcDef") or {}
            if target.get("name"):
                observed.add(target["name"])
            else:
                unresolved = True
        sites[line] = dict(confirmed=sorted(known & observed), missing=sorted(known - observed),
                           other=sorted(observed - known), unresolved=unresolved)
    return sites


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("graph", type=Path)
    args = parser.parse_args()
    sites = inspect(load(args.graph))
    print(json.dumps(sites, indent=2))
    raise SystemExit(any(site["missing"] for site in sites.values()))
