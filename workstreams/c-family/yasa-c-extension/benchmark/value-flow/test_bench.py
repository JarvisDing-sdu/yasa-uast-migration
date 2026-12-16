"""Tests of the protocol; no YASA installation is required."""

import csv
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import bench
from catalog import ROOT, expected, fingerprint, inventory, read_catalog
from delivery import check_configs, decode, token, write_views
from runtime import MATRIX, classify, observe, parse_result, validate, witness
from scoring import load_predictions, score


class Fixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries, cls.units = read_catalog()
        cls.truth = expected(cls.entries)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)


class CatalogTest(Fixture):
    def test_frozen(self):
        bench.check_release(self.entries, self.units)
        self.assertEqual(len(self.entries), 288)
        self.assertEqual(len(self.units), 72)
        self.assertEqual(len(self.truth), 576)
        self.assertEqual(sum(self.truth.values()), 288)
        self.assertEqual(sum(len(unit.functions) for unit in self.units.values()), 574)
        self.assertEqual(sum(v["positive"] == "a" for v in self.entries.values()), 144)

    def test_no_copied_bodies(self):
        seen = {}
        for unit in self.units.values():
            for fname, (_, text) in unit.functions.items():
                body = "".join(text.partition("{")[2].split())
                self.assertNotIn(body, seen, f"{fname} duplicates {seen.get(body)}")
                seen[body] = fname

    def test_no_item_in_both_splits(self):
        def items(key):
            return {r["item"] for r in self.entries.values() if r["split"] == key}

        self.assertTrue(items("core").isdisjoint(items("review")))
        self.assertEqual(len(items("review")), 15)

    def test_label_flip_stops_release(self):
        rows = {k: dict(row) for k, row in self.entries.items()}
        rows["alias"]["positive"] = "b"
        self.assertNotEqual(expected(rows), self.truth)
        self.copy_source()
        path = self.path / "expected.csv"
        path.write_text(
            path.read_text(encoding="utf8").replace(",alias,a,", ",alias,b,"), encoding="utf8"
        )
        self.assertNotEqual(fingerprint(self.path), fingerprint())
        f = self.path / "release.json"
        f.write_text(
            json.dumps(
                dict(inventory(self.entries, self.units), dataset_sha256=fingerprint(self.path))
            ),
            encoding="utf8",
        )
        with self.assertRaisesRegex(ValueError, "release"):
            bench.check_release(self.entries, self.units, f)

    def copy_source(self):
        shutil.copytree(ROOT / "cases", self.path / "cases")
        shutil.copy(ROOT / "expected.csv", self.path)

    def test_extra_translation_unit(self):
        self.copy_source()
        (self.path / "cases" / "unlisted.c").touch()
        with self.assertRaisesRegex(ValueError, "source/manifest mismatch"):
            read_catalog(self.path)

    def test_missing_configuration(self):
        self.copy_source()
        path = self.path / "expected.csv"
        rows = path.read_text(encoding="utf8").splitlines()
        path.write_text("\n".join(r for r in rows if ",config@1," not in r), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "configurations"):
            read_catalog(self.path)

    def test_duplicate_id(self):
        self.copy_source()
        path = self.path / "expected.csv"
        rows = path.read_text(encoding="utf8").splitlines()
        path.write_text("\n".join(rows + [rows[1]]), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            read_catalog(self.path)

    def test_unbound_case(self):
        self.copy_source()
        file = self.path / "cases/accuracy/fields/record.c"
        file.write_text(
            file.read_text(encoding="utf8").replace("field_b(", "field_c("), encoding="utf8"
        )
        with self.assertRaises(ValueError):
            read_catalog(self.path)

    def test_missing_function(self):
        self.copy_source()
        file = self.path / "cases/accuracy/fields/record.c"
        file.write_text(file.read_text(encoding="utf8").split("int field_b(")[0], encoding="utf8")
        with self.assertRaisesRegex(ValueError, "two complete functions"):
            read_catalog(self.path)


class ScoringTest(Fixture):
    def test_perfect(self):
        report = score(self.entries, self.truth)
        for group in ("splits", "axes", "groups", "levels", "items"):
            self.assertEqual(sum(x["pairs"] for x in report[group].values()), 288)
            for r in report[group].values():
                self.assertEqual(r["pair_rate"], 1)
                self.assertEqual(r["F1"], 1)
        self.assertEqual(report["errors"], [])

    def test_one_error_each_way(self):
        pred = dict(self.truth)
        pred.update({"alias.a": False, "alias.b": True})
        report = score(self.entries, pred)
        overall = report["overall"]
        self.assertEqual([overall[k] for k in ("TP", "FP", "FN", "TN")], [287, 1, 1, 287])
        self.assertEqual(overall["pairs_passed"], 287)
        self.assertEqual(report["groups"]["memory"]["pairs_passed"], 71)
        self.assertEqual(report["splits"]["review"]["pair_rate"], 1)
        self.assertEqual({e["kind"] for e in report["errors"]}, {"FN", "FP"})
        self.assertAlmostEqual(overall["F1"], 287 / 288)

    def test_identical_counts_different_pairs(self):
        pred = dict(self.truth)
        pred.update({"alias.a": False, "field.a": True})
        report = score(self.entries, pred)
        self.assertEqual(report["overall"]["pairs_passed"], 286)
        self.assertAlmostEqual(report["overall"]["F1"], 287 / 288)

    def test_trivial_predictions(self):
        for label in (True, False):
            total = score(self.entries, dict.fromkeys(self.truth, label))["overall"]
            self.assertEqual(total["pairs_passed"], 0)
            self.assertEqual(total["precision"], 0.5 if label else None)
            self.assertEqual(total["recall"], int(label))
            self.assertEqual(total["specificity"], int(not label))

    def test_wrong_ids_and_types(self):
        for pred in ({}, dict(self.truth, other=True), dict.fromkeys(self.truth, 1)):
            with self.assertRaises(ValueError):
                score(self.entries, pred)

    def test_csv(self):
        f = self.path / "pred.csv"
        for rows in (
            "alias.a,T\nalias.a,F",
            "alias.a,",
            "alias.a,unknown",
            "alias.a,F,extra",
            ",F",
        ):
            f.write_text("id,prediction\n" + rows, encoding="utf8")
            with self.assertRaises(ValueError):
                load_predictions(f)

    def test_cli_refuses_partial_results(self):
        path = self.path / "short.csv"
        path.write_text("id,prediction\nalias.a,T\n", encoding="utf8")
        r = subprocess.run(
            [sys.executable, ROOT / "bench.py", "score", path], capture_output=True, text=True
        )
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("missing 575", r.stderr)
        self.assertEqual(r.stdout, "")

    def test_bom_and_order(self):
        path = self.path / "reversed.csv"
        path.write_text(
            "id,prediction\n"
            + "".join(f"{i},{'T' if self.truth[i] else 'F'}\n" for i in reversed(self.truth)),
            encoding="utf-8-sig",
        )
        self.assertEqual(load_predictions(path), self.truth)


class RuntimeTest(Fixture):
    def test_k_is_independent(self):
        self.assertFalse(classify([0] * 4 + [1] * 4))
        self.assertTrue(classify([0] * 7 + [1]))
        self.assertEqual(witness([3] * 4 + [4] * 4), [3, 4])
        self.assertEqual(witness([0] * 7 + [1]), dict(k=1, x=[0, 3], returns=[0, 1]))
        for vals in ([0] * 7, [0] * 9, [False] * 8):
            with self.assertRaises(ValueError):
                classify(vals)

    def test_bad_observations(self):
        for text in ["", "0 0 0 1\n0 0 0 1\n", "0 0 8 2\n", "3 0 1 2\n"]:
            with self.assertRaises(ValueError):
                parse_result(["x"], text)
        data = "\n".join(f"{i} 0 {j} {i}" for i in range(3) for j in range(8))
        with self.assertRaisesRegex(ValueError, "order-sensitive"):
            parse_result(["x"], data)

    def test_strict_runtime_comparison(self):
        raw = {key: [0] * 7 + [int(value)] for key, value in self.truth.items()}
        with self.assertRaisesRegex(ValueError, "label mismatch"):
            validate(self.entries, {**raw, "alias.a": [0] * 8})
        with self.assertRaisesRegex(ValueError, "different return values"):
            validate(self.entries, {**raw, "alias.a": [0] * 7 + [2]}, raw)
        with self.assertRaisesRegex(ValueError, "key set"):
            validate(self.entries, {})

    def test_runtime_matrix(self):
        baseline = None
        for cc, opt in MATRIX:
            data = observe(self.entries, cc, opt)
            validate(self.entries, data, baseline)
            baseline = data
        self.assertEqual(baseline["field.a"], [0] * 4 + [1] * 4)
        self.assertEqual(baseline["field.b"], [0, 1, 2, 3] * 2)
        self.assertEqual(baseline["config@0.a"], baseline["config@1.b"])
        self.assertNotEqual(baseline["config@0.a"], baseline["config@1.a"])


class ExportTest(Fixture):
    def setUp(self):
        super().setUp()
        self.index = write_views(self.path, self.entries, self.units, "test-seed")

    def test_config_and_no_answer_markers(self):
        check_configs(self.path, self.entries, self.units, self.index)
        exam = self.path / "exam"
        self.assertEqual(len(list((exam / "src").glob("*.c"))), 576)
        self.assertEqual(len(list((self.path / "review").rglob("config.json"))), 72)
        for path in exam.rglob("*"):
            if path.is_file():
                self.assertNotIn(
                    path.name, {"expected.csv", "config.json", "key.json", "index.csv"}
                )
                text = path.read_text(encoding="utf8")
                self.assertNotIn("real case =", text)
                if path.parent.name == "src":
                    self.assertRegex(path.name, r"^vf_[0-9a-f]{20}\.c$")
                    self.assertIn(f"int {path.stem}(int x, int k)", text)
        with (exam / "predictions.csv").open(encoding="utf8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([r["id"] for r in rows], sorted(v[2] for v in self.index.values()))
        self.assertTrue(all(not r["prediction"] for r in rows))

    def test_corrupt_compose(self):
        f = next((self.path / "review").rglob("config.json"))
        f.write_text(f.read_text(encoding="utf8").replace(" && !", " || !", 1), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "invalid compose"):
            check_configs(self.path, self.entries, self.units, self.index)

    def test_round_trip(self):
        inv = decode(self.entries, self.path / "key.json")
        f = self.path / "sub.csv"
        f.write_text(
            "id,prediction\n"
            + "".join(
                f"{anon},{'T' if self.truth[key] else 'F'}\n"
                for key, (_, _, anon) in self.index.items()
            ),
            encoding="utf8",
        )
        self.assertEqual(load_predictions(f, inv), self.truth)
        self.assertNotEqual(token("another", "alias.a"), token("test-seed", "alias.a"))
        with self.assertRaisesRegex(ValueError, "unknown exam ID"):
            load_predictions(f, {})
        with self.assertRaisesRegex(ValueError, "empty export"):
            write_views(self.path, self.entries, self.units, "again")

    def test_wrong_version(self):
        f = self.path / "key.json"
        data = json.loads(f.read_text(encoding="utf8"))
        data["version"] = "different"
        f.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "different dataset"):
            decode(self.entries, f)

    def test_archived_exam(self):
        from zipfile import ZipFile

        from delivery import archive

        archive(self.path / "exam")
        with ZipFile(self.path / "exam.zip") as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(z.namelist(), sorted(z.namelist()))
            self.assertEqual(len({f.date_time for f in z.infolist()}), 1)
            for p in z.namelist():
                self.assertTrue(p.startswith("exam/"))
                self.assertNotIn(
                    Path(p).name, {"key.json", "config.json", "index.html", "expected.csv"}
                )
                self.assertEqual(z.read(p), (self.path / p).read_bytes())

    def test_edited_metadata(self):
        file = self.path / "review" / "sast-c" / "engine" / self.index["alias.a"][0]
        file.write_text(
            file.read_text(encoding="utf8").replace("real case = true", "real case = false"),
            encoding="utf8",
        )
        with self.assertRaisesRegex(ValueError, "wrong metadata"):
            check_configs(self.path, self.entries, self.units, self.index)


class EvidenceTest(Fixture):
    def test_observation_witnesses(self):
        data = ROOT / "evidence" / "observations.csv"
        evidence = json.loads((ROOT / "evidence" / "verification.json").read_text(encoding="utf8"))
        self.assertEqual(evidence["observations_sha256"], bench.sha(data.read_bytes()))
        self.assertEqual(
            evidence["protocol_sha256"], inventory(self.entries, self.units)["protocol_sha256"]
        )
        records = {}
        with data.open(encoding="utf8") as f:
            for row in csv.DictReader(f):
                self.assertNotIn(row["id"], records)
                values = [int(row[f"x{x}_k{k}"]) for k in (0, 1) for x in range(4)]
                records[row["id"]] = values
                self.assertEqual("T" if classify(values) else "F", row["label"])
                self.assertEqual(witness(values), json.loads(row["witness_or_constants"]))
        validate(self.entries, records)
        digest = bench.sha(json.dumps(records, sort_keys=True, separators=(",", ":")).encode())
        self.assertEqual(len(evidence["builds"]), 4)
        self.assertTrue(all(build["values_sha256"] == digest for build in evidence["builds"]))

    def test_consistent_snapshot(self):
        for name in ("verification", "uast-cli", "uast-native", "uast-exam"):
            info = json.loads((ROOT / "evidence" / (name + ".json")).read_text(encoding="utf8"))
            self.assertEqual(info["dataset_sha256"], fingerprint())
        for name in ("xast-local", "xast-main"):
            info = json.loads((ROOT / "evidence" / (name + ".json")).read_text(encoding="utf8"))
            summary = info["local_c11_values"]
            self.assertEqual(summary["items"], len(self.units))
            self.assertEqual(summary["scenes"], len(self.entries))
            self.assertEqual(summary["accuracy"] + summary["completeness"], len(self.entries))

    def test_review_view_matches_observations(self):
        from delivery import review_html

        with (ROOT / "evidence" / "observations.csv").open(encoding="utf8") as f:
            raw = {
                r["id"]: [int(r[f"x{x}_k{k}"]) for k in (0, 1) for x in range(4)]
                for r in csv.DictReader(f)
            }
        page = review_html(self.entries, self.units, raw)
        data = json.loads(page.partition('type="application/json">')[2].partition("</script>")[0])
        self.assertEqual(data["digest"], fingerprint())
        self.assertEqual(len(data["rows"]), len(self.entries))
        self.assertEqual({s["key"]: s["values"] for r in data["rows"] for s in r["samples"]}, raw)


if __name__ == "__main__":
    unittest.main()
