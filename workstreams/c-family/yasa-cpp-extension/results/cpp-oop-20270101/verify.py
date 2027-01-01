"""Offline checks of the published measurements. Requires Python 3.9+."""
import csv
import json
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "evidence"


def load(name):
    return json.loads((DATA / name).read_bytes())


def rows(name):
    with (DATA / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def index(records):
    result = {r["key"]: r for r in records}
    assert len(result) == len(records) == 140
    return result


def check_cases():
    programs = index(load("programs.json"))
    observations = index(load("observations.json"))
    cases = index(rows("cases.csv"))
    isolated = index(rows("isolation.csv"))
    assert cases.keys() == observations.keys() == programs.keys() == isolated.keys()
    edges = defaultdict(dict)
    for e in rows("edges.csv"):
        key, mode, label = e["key"], e["mode"], e["label"]
        assert mode in ("graph", "combined") and label not in edges[key, mode]
        p = programs[key]
        assert int(e["site"]) == p["calls"][label]
        assert int(e["target"]) == p["defs"][label]
        hit = e["target"] in e["actual"].split()
        assert e["hit"] == str(hit)
        edges[key, mode][label] = hit

    groups = defaultdict(Counter)
    for key, row in cases.items():
        p, o = programs[key], observations[key]
        assert sha256(p["source"].encode()).hexdigest() == row["sha256"]
        assert sha256(p["instrumented"].encode()).hexdigest() == p["trace_sha"]
        raw = {(r["type"], r["choice"]): r for r in o["oracle"]}
        assert len(raw) == len(o["oracle"]) == 4
        for bit in (0, 1):
            plain, probe = raw["unit", bit], raw["instrumented", bit]
            assert plain["exit"] == probe["exit"] == 0
            assert plain["out"] == probe["out"]
            assert plain["out"][:2] == ["jade-17", "clean"]
        assert set(p["calls"]) == {v for r in o["oracle"] for v in r["events"]}
        positive = any(raw["unit", i]["out"][2] == "jade-17" for i in (0, 1))
        assert positive == key.endswith("T")
        alerts = {r["line"] for r in o["events"]}
        assert p["obs"]["pos"] in alerts and p["obs"]["neg"] not in alerts
        found = p["obs"]["check"] in alerts
        assert isolated[key]["original"] == isolated[key]["isolated"] == str(found)
        score = ("TP" if found else "FN") if positive else ("FP" if found else "TN")
        assert row["score"] == score
        stats = groups[row["group"]]
        stats[score] += 1
        stats[row["status"]] += 1
        stats["pairs"] += int(positive)
        stats["edges"] += len(p["calls"])
        for mode in ("graph", "combined"):
            targets = edges[key, mode]
            assert targets.keys() == p["calls"].keys()
            hits = sum(targets.values())
            assert hits == int(row[mode + "_hits"])
            stats[mode + "_hit"] += hits
        if positive:
            other = cases[key[:-1] + "F"]
            assert other["group"] == row["group"]
            stats["pair_pass"] += int(score == "TP" and other["score"] == "TN")
    assert len(groups) == 7
    groups["all"] = sum(groups.values(), Counter())
    for row in rows("groups.csv"):
        stats = groups[row["group"]]
        for k in ("pairs", "edges", "graph_hit", "combined_hit", "TP", "FN", "FP",
                  "TN", "pair_pass", "complete", "partial"):
            assert int(row[k]) == stats[k], (row["group"], k)
        assert int(row["missing"]) == stats["edges"] - stats["graph_hit"]
    s = groups["all"]
    print(f"Controlled: edges {s['graph_hit']}/{s['edges']} and "
          f"{s['combined_hit']}/{s['edges']}, paired passes {s['pair_pass']}/{s['pairs']}, "
          f"FN {s['FN']}, FP {s['FP']}")


def check_juliet():
    data = rows("juliet.csv")
    assert len(data) == len({(r["target"], r["case"]) for r in data}) == 1280
    traces = rows("juliet-traces.csv")
    assert all(t["root"] == "badVaSink" and t["cross_files"] == "False" for t in traces)
    counts = Counter((t["target"], t["case"], t["side"]) for t in traces)
    for r in data:
        for side in ("bad", "good"):
            assert int(r[side + "_hits"]) == counts[r["target"], r["case"], side]
    for target in ("juliet", "windows"):
        selection = [r for r in data if r["target"] == target]
        assert Counter(r["flow"] for r in selection) == dict.fromkeys(["81", "82", "83", "84"], 160)
        print(target, dict(Counter(r["coverage"] for r in selection)))
    for s in rows("juliet-groups.csv"):
        part = [r for r in data if r["target"] == s["target"] and
                r["coverage"] == s["status"] and s["flow"] in ("all", r["flow"])]
        assert len(part) == int(s["count"])
        for name, key in (("bad", "bad_hits"), ("good", "good_hits"), ("cross", "across_files")):
            assert int(s[name]) == sum(int(r[key]) > 0 for r in part)
        for k in ("action", "ctor", "dtor"):
            answers = [int(r[k]) for r in part if r[k] != ""]
            assert s[k] == (f"{sum(answers)}/{len(answers)}" if answers else "")


def check_jsoncpp():
    runs = load("json-checks.json")
    assert len(runs) == 8
    for run in runs:
        assert run["exit"] == 0 and run["observed"] == run["expected"]
        if run["case"].endswith("probed"):
            assert [int(s.split(":")[1]) for s in run["trace"]] == [
                2006, 1994, 1880, 1848, 1986, 1858, 992]
    for side in ("positive", "negative"):
        sites = [r for r in rows("json-sites.csv") if r["variant"] == side]
        assert len(sites) == 6
        missed = [int(r["call"]) for r in sites if r["callee"] not in r["target_lines"].split(",")]
        assert sorted(missed) == [1988, 2002, 2003]
        status = load("json-evaluation.json")[side]
        assert status["default_status"] == "failed" and status["graph_status"] == "partial"
        assert status["worker_state"]["exceptionCount"] == 186
        assert status["isolated_main"]["worker_state"]["exceptionCount"] == 0
    assert load("stream-T.json")["hits"] == [6, 9]
    assert load("stream-F.json")["hits"] == [6]
    print("JsonCpp: 8 native runs, 3 missing targets, both default scans failed")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O so validation assertions are active.")
    for line in (HERE / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, rel = line.split("  ", 1)
        assert sha256((HERE / rel).read_bytes()).hexdigest() == digest, rel
    check_cases()
    check_juliet()
    check_jsoncpp()
    print("OK")
