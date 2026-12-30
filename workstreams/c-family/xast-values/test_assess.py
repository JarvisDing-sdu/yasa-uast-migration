"""Protocol integrity tests. The slower real compiler and UAST runs are separate."""

from copy import deepcopy
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest

from family import (
    Bank,
    RULES,
    ROOT,
    BASE,
    CPP,
    C_EXT,
    runtime,
    label_from_grid,
    check_rules,
    source_link,
    group_rows,
    dump,
)
from build import grouped, verify
from grade import grade, submission
from shipping import texts, identities, decode, write_views, check_view, bundle
from zipfile import ZipFile


class Roster(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b = Bank.load()
        cls.data = cls.b.check()
        cls.truth = cls.b.truth()

    def test_total(self):
        self.assertEqual(
            (len(self.b.units), len(self.b.entries), len(self.truth)), (200, 800, 1600)
        )
        self.assertEqual(self.data["overall"]["symbols"], 1598)

    def test_languages(self):
        self.assertEqual(
            {k: v["scenes"] for k, v in self.data["languages"].items()},
            {"c": 400, "cpp": 400},
        )
        self.assertEqual(
            {k: len(v) for k, v in self.b.index().items()},
            {BASE: 288, C_EXT: 112, CPP: 400},
        )

    def test_single_split(self):
        for item, group in group_rows(self.b.entries, "item").items():
            self.assertEqual(len(group), 4, item)
            self.assertEqual(len({r["split"] for r in group.values()}), 1, item)

    def test_source_links(self):
        for row in self.b.entries.values():
            self.assertTrue((ROOT / source_link(row)).is_file(), row["pair"])

    def test_controls_in_both_languages(self):
        for lang, data in self.data["languages"].items():
            for axis in ("levels", "splits", "axes"):
                self.assertEqual(sum(data[axis].values()), data["scenes"], lang)

    def test_coverage_of_roles(self):
        for pair in self.b.entries:
            self.assertNotEqual(self.truth[pair + ".a"], self.truth[pair + ".b"], pair)

    def test_config_variants(self):
        self.assertNotEqual(self.truth["config@0.a"], self.truth["config@1.a"])
        self.assertEqual(
            len({k for t in grouped(self.b) for k in t.names}), len(self.truth)
        )

    def test_coroutine_first_resume(self):
        self.assertTrue(
            sum(self.truth[k] for k in self.truth if k.startswith("cx_coro_wait.")) == 1
        )

    def test_mixed_build(self):
        target = next(t for t in grouped(self.b) if t.cohort == CPP)
        self.assertEqual(
            {p.name for p in target.sources if p.parent.name == "shared"},
            {"bridge.cpp", "c_api.c"},
        )

    def test_changed_rule_rejected(self):
        for key, new in [("T", "constant"), ("F", "ever changes"), ("pair", "either")]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                check_rules({**RULES, key: new})

    def test_swapped_grid_fails(self):
        cfg = deepcopy(RULES)
        cfg["observation"]["x"].reverse()
        with self.assertRaises(ValueError):
            check_rules(cfg)


class NumericMeaning(unittest.TestCase):
    def test_all_binary_vectors(self):
        for bits in range(256):
            v = [(bits >> j) & 1 for j in range(8)]
            truth = bits not in (0, 15, 240, 255)
            self.assertEqual(label_from_grid(v), truth, bits)
            self.assertEqual(runtime.classify(v), truth, bits)
            proof = runtime.witness(v)
            if truth:
                a, b = proof["x"]
                i = 4 * proof["k"]
                self.assertNotEqual(v[i + a], v[i + b])
                self.assertEqual(proof["returns"], [v[i + a], v[i + b]])
            else:
                self.assertEqual(proof, [v[0], v[4]])

    def test_k_only(self):
        self.assertFalse(label_from_grid([-7] * 4 + [12] * 4))

    def test_last_point_only(self):
        self.assertTrue(label_from_grid([42] * 7 + [7]))

    def test_invalid_values(self):
        for v in ([], [0] * 7, [0] * 9, [0] * 7 + [0.0], [0] * 7 + [False], [None] * 8):
            with self.subTest(v=v), self.assertRaises(ValueError):
                label_from_grid(v)

    def test_order_dependence(self):
        output = "".join(
            f"{p} 0 {q} {q + (p == 2)}\n" for p in range(3) for q in range(8)
        )
        with self.assertRaisesRegex(ValueError, "order-sensitive"):
            runtime.parse_result(["f"], output)

    def test_bad_execution_logs(self):
        for output in ("", "0 0 0 1\n0 0 0 1\n", "0 1 2 3\n", "1 0 8 3\n"):
            with self.subTest(case=output), self.assertRaises(ValueError):
                runtime.parse_result(["f"], output)

    def test_changed_value_with_same_label(self):
        b = Bank.load()
        expected = {
            key: ([0, 1, 2, 3] * 2 if value else [4] * 8)
            for key, value in b.truth().items()
        }
        bad = deepcopy(expected)
        k = next(k for k, v in b.truth().items() if v)
        bad[k][0] += 1
        with self.assertRaisesRegex(ValueError, "different return values"):
            verify(b, bad, expected)


class Scoring(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b = Bank.load()
        cls.truth = cls.b.truth()

    def test_ideal(self):
        r = grade(self.b, self.truth)
        self.assertEqual(r["overall"]["pairs_passed"], 800)
        self.assertEqual(r["overall"]["precision"], 1)
        self.assertEqual(r["overall"]["recall"], 1)
        self.assertEqual(r["overall"]["accuracy"], 1)
        self.assertEqual(r["items_macro_mean"]["pair_rate"], 1)
        self.assertEqual(r["errors"], [])

    def test_all_positive(self):
        r = grade(self.b, dict.fromkeys(self.truth, True))["overall"]
        self.assertEqual((r["precision"], r["recall"], r["pairs_passed"]), (0.5, 1, 0))

    def test_all_negative(self):
        r = grade(self.b, dict.fromkeys(self.truth, False))["overall"]
        self.assertEqual((r["precision"], r["recall"], r["pairs_passed"]), (None, 0, 0))

    def test_one_half_wrong(self):
        for actual in (True, False):
            k = next(
                k for k, v in self.truth.items() if v != actual and k.startswith("cx_")
            )
            r = grade(self.b, {**self.truth, k: actual})
            self.assertEqual(r["overall"]["pairs_passed"], 799)
            self.assertEqual(r["languages"]["cpp"]["pairs_passed"], 399)
            self.assertEqual(r["languages"]["c"]["pairs_passed"], 400)
            self.assertEqual(r["errors"][0]["kind"], "FP" if actual else "FN")
            self.assertTrue(r["errors"][0]["source"].endswith(".cpp"))

    def test_language_subset(self):
        c = {k: v for k, v in self.truth.items() if not k.startswith("cx_")}
        self.assertEqual(grade(self.b, c, "c")["overall"]["pairs"], 400)
        with self.assertRaises(ValueError):
            grade(self.b, c)
        with self.assertRaises(ValueError):
            grade(self.b, self.truth, "c")

    def test_invalid_scope(self):
        with self.assertRaises(ValueError):
            grade(self.b, self.truth, "unknown")

    def test_no_bool_coercion(self):
        with self.assertRaises(ValueError):
            grade(self.b, {**self.truth, next(iter(self.truth)): 1})

    def test_invalid_csv(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "answer.csv"
            for text in (
                "",
                "prediction,id\n",
                "id,prediction\nq,T\nq,T\n",
                "id,prediction\nold,T\n",
                "id,prediction\nq,F,1\n",
                "id,prediction\n,T\n",
                "id,prediction\nq,\n",
                "id,prediction\nq,t\n",
                "id,prediction\nq,F\n\n",
            ):
                p.write_text(text)
                with (
                    self.subTest(text=text),
                    self.assertRaises((ValueError, csv.Error)),
                ):
                    submission(self.b, p)


class Materials(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank = Bank.load()
        cls.seed = "c7" * 32
        cls.exam, cls.review, cls.refs = texts(cls.bank, cls.seed)

    def test_no_labels_or_answers_in_exam(self):
        for path, text in self.exam.items():
            self.assertNotIn("key.json", path)
            self.assertNotIn("expected.csv", path)
            self.assertNotIn("config.json", path)
            self.assertNotIn("evaluation information start", text)
            self.assertNotIn("real case =", text)
            self.assertNotIn(self.seed, text)
        self.assertEqual(
            set(n.split("/")[0] for n in self.exam),
            {"README.md", "src", "support", "predictions.csv"},
        )

    def test_opaque_names(self):
        names = identities(self.bank, self.seed)
        for path, text in self.exam.items():
            if not path.startswith("src/"):
                continue
            stem = Path(path).stem
            self.assertRegex(stem, "^vf_[a-f0-9]{24}$")
            self.assertIn(stem, names)
            self.assertIn("int " + stem + "(int x, int k)", text)
        rows = list(csv.DictReader(io.StringIO(self.exam["predictions.csv"])))
        self.assertEqual([r["id"] for r in rows], sorted(names))
        self.assertTrue(all(r["prediction"] == "" for r in rows))

    def test_config_references(self):
        count = 0
        files = set()
        for rel, text in self.review.items():
            if not rel.endswith("config.json"):
                continue
            config = json.loads(text)
            groups = config[Path(rel).parent.name]
            self.assertEqual(len(groups), 1)
            item = groups[0]
            for level in item["scene_levels"]:
                self.assertIn(level["level"], ["1", "2", "3"])
                for scene in level["scene_list"]:
                    count += 1
                    t, f = scene["compose"].split(" && !")
                    for file, sign in [(t, "true"), (f, "false")]:
                        path = str(Path(rel).parent / file)
                        self.assertNotIn(path, files)
                        files.add(path)
                        body = self.review[path]
                        self.assertIn("// real case = " + sign, body)
                        self.assertIn("// bind_url = " + path, body)
                        self.assertIn("// scene introduction = " + scene["scene"], body)
                        self.assertIn(
                            "// evaluation item = " + item["evaluation_item"], body
                        )
        self.assertEqual(count, 800)
        self.assertEqual(len(files), 1600)

    def test_config_expansions(self):
        for flag in ("0", "1"):
            for side in "ab":
                rel, _ = self.refs[f"config@{flag}.{side}"]["exam"]
                self.assertTrue(
                    self.exam[rel].startswith("#define USE_FIRST " + flag + "\n")
                )

    def test_seeds(self):
        other = identities(self.bank, "11" * 32)
        now = identities(self.bank, self.seed)
        self.assertTrue(set(now).isdisjoint(other))
        self.assertEqual(set(now.values()), set(other.values()))
        with self.assertRaises(ValueError):
            identities(self.bank, "abc")

    def test_packaging_and_grading(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "paper"
            write_views(self.bank, folder, self.seed)
            with self.assertRaises(FileExistsError):
                write_views(self.bank, folder, self.seed)
            self.assertEqual(check_view(self.bank, folder / "exam", "exam"), self.refs)
            archive = Path(tmp) / "exam.zip"
            bundle(folder / "exam", archive)
            with ZipFile(archive) as z:
                self.assertEqual(set(z.namelist()), set(self.exam))
            key = folder / "key.json"
            mapping = decode(self.bank, key)
            truth = self.bank.truth()
            output = Path(tmp) / "returned.csv"
            output.write_text(
                "id,prediction\n"
                + "".join(
                    f"{i},{'T' if truth[k] else 'F'}\n"
                    for i, k in reversed(list(mapping.items()))
                )
            )
            self.assertEqual(
                submission(self.bank, output, key)["overall"]["pairs_passed"], 800
            )
            with self.assertRaises(ValueError):
                submission(self.bank, output)
            (folder / "exam" / "README.md").write_text("tampered")
            with self.assertRaises(ValueError):
                check_view(self.bank, folder / "exam", "exam")
            info = json.loads(key.read_text())
            dump(key, {**info, "seed": "f1" * 32})
            with self.assertRaises(ValueError):
                decode(self.bank, key)
            dump(key, {**info, "version": "old"})
            with self.assertRaises(ValueError):
                decode(self.bank, key)


if __name__ == "__main__":
    unittest.main()
