"""Fault injection and cross-checks, all offline and without the two compilers."""

import copy
import csv
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import api_checks
from assess import read_reference
from astcheck import save, sha, verify_manifest
from compare_exports import units, compare
from family import Bank
from projects import language_rows, matches_database, normalized
from repeat_projects import stable_rows
from retry_sample import choose
from semantic_review import canonical, clue, read_table
from verify_evidence import E, get, verify_table
import verify_more as more


class Supplemental(unittest.TestCase):
    def test_missing_frontend_json_key(self):
        from astcheck import totals
        import json

        item = dict(
            entry="1" * 64,
            diagnostics={},
            error="unavailable",
            file="unit.cc",
            root=False,
            status="failed",
            frontend=None,
            syntax=None,
            exit=2,
        )
        data = json.loads(json.dumps(totals([item])))
        self.assertEqual(data["frontends"], {"null": 1})
        verify_table(
            {
                item["entry"]: dict(
                    item,
                    exit="2",
                    root="False",
                    frontend="",
                    syntax="",
                    diagnostics="{}",
                )
            },
            data,
        )

    def test_priority_never_counts_a_pair_twice(self):
        from matrix import priority

        affected = {r["id"]: r for r in get("context/affected")}
        queue = priority(Bank.load(), affected)
        extra = {
            key.split(".")[0] for key, row in affected.items() if row["additional"]
        }
        ties = set(get("projections/native")["unresolved"])
        self.assertEqual(len(queue), len(extra | ties))
        self.assertEqual({r["pair"] for r in queue}, extra | ties)
        self.assertEqual(
            {r["pair"] for r in queue if r["reason"] == "both"}, extra & ties
        )
        self.assertEqual(
            sum(r["additional_a"] + r["additional_b"] for r in queue),
            get("context/summary")["totals"]["increased_reports"],
        )

    def test_repeated_clean_builds(self):
        more.repeats()

    def test_report_totals(self):
        from matrix import projects_table, reason_map

        table = projects_table()
        self.assertEqual(len(table), 20)
        self.assertEqual(len({r["key"] for r in table}), 20)
        self.assertEqual(sum(r["api_tests"] for r in table), 80)
        self.assertEqual(
            sum(r["candidate_diagnostics"] for r in table),
            sum(r["candidate_reports"] for r in reason_map()),
        )
        self.assertEqual(sum(r["units"] for r in table), 1566)
        self.assertEqual(sum(r["files"] for r in table), 1523)

    def test_default_grouped_contract(self):
        from compare_papers import output

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            save(path / "summary.json", {"partial_units": 0})
            save(path / "diagnostics.json", [])
            t = path / "functions.csv"
            good = "file,fn,location,args,returns,nodes,shape_sha256\nsrc/a.cpp,a,True,True,True,2,digest\n"
            t.write_text(good)
            self.assertEqual(output(path, {"a": "key"})[1], {"key": [2, "digest"]})
            with self.assertRaisesRegex(ValueError, "identity"):
                output(path, {"b": "key"})
            t.write_text(good.replace("src/a.cpp", "src/wrong.cpp"))
            with self.assertRaisesRegex(ValueError, "definition"):
                output(path, {"a": "key"})

    def test_every_api_formula(self):
        more.formulas()
        with self.assertRaises(KeyError):
            more.evaluate("unrecognized", 3, 0)

    def test_alias_and_templates(self):
        more.projections(Bank.load())

    def test_integer_precision(self):
        more.wide()

    def test_lvalue_assignment(self):
        more.lvalues()

    def test_more_builds(self):
        more.extra_projects()
        more.retries()

    def test_new_exam(self):
        more.reissue(Bank.load())

    def test_formula_distinct_per_k(self):
        vectors = [[0, 1, 2, 3] * 2, [1] * 4 + [2] * 4, [0] * 8, [0] * 7 + [1]]
        self.assertEqual(api_checks.labels(vectors), ["T", "F", "F", "T"])
        with self.assertRaises(ValueError):
            api_checks.labels([vectors[0]] * 4)
        vectors[0][0] = False
        with self.assertRaises(ValueError):
            api_checks.labels(vectors)

    def test_driver_faults(self):
        raw = [
            [p, i, i % 4, i // 4, 2, i + 2]
            for p, order in enumerate(
                [range(8), reversed(range(8)), [3, 4, 5, 6, 7, 0, 1, 2]]
            )
            for i in order
        ]

        def table(arr):
            return "\n".join(" ".join(str(x) for x in row) for row in arr)

        ref = [list(col) for col in list(zip(*raw[:8]))[2:]]
        self.assertEqual(api_checks.check_output(table(raw), ref), ref)
        changed = copy.deepcopy(raw)
        changed[9][2] += 1
        for bad in [
            raw[:-1],
            sorted(raw),
            raw + [raw[-1]],
            changed,
            [raw[0][:-1]] + raw[1:],
        ]:
            with self.assertRaises(ValueError):
                api_checks.check_output(table(bad), ref)


class ArchiveRows(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def test_observation_hash(self):
        rec = get("verification")
        save(self.dir / "verification.json", rec)
        (self.dir / "observations.csv").write_bytes(
            (E / "observations.csv").read_bytes() + b"\n"
        )
        with self.assertRaisesRegex(ValueError, "changed"):
            read_reference(self.dir, Bank.load())

    def test_witness_rechecked_after_rehash(self):
        p = self.dir / "observations.csv"
        with (E / "observations.csv").open() as f:
            rows = list(csv.reader(f))
        rows[1][-1] = "null"
        with p.open("w", newline="") as file:
            csv.writer(file).writerows(rows)
        rec = get("verification")
        rec["observations_sha256"] = sha(p.read_bytes())
        save(self.dir / "verification.json", rec)
        with self.assertRaisesRegex(ValueError, "witness"):
            read_reference(self.dir, Bank.load())

    def test_signature_projection_rows(self):
        p = self.dir / "projection.csv"
        src = (E / "projections/grouped.csv").read_text().splitlines()
        for body in [
            [src[0], src[1], src[1]],
            [src[0], src[1][:-1]],
            [src[0] + "extra", src[1]],
        ]:
            p.write_text("\n".join(body))
            with self.assertRaises(ValueError):
                read_table(p)

    def test_duplicate_database_row(self):
        p = self.dir / "test.csv"
        rows = (E / "heldout/zstd.csv").read_text().splitlines()
        p.write_text("\n".join([*rows, rows[1]]))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            units(p)

    def test_partial_cannot_be_clean_or_inverse(self):
        rows = units(E / "heldout/flags/onetbb.csv")
        target = get("heldout/flags/comparison")["export"]
        for from_, to in [
            ("partial_conversion", "no_syntax_errors"),
            ("no_syntax_errors", "partial_conversion"),
        ]:
            source = copy.deepcopy(rows)
            row = next(n for n in source.values() if n["status"] == from_)
            row["status"] = to
            with self.assertRaisesRegex(ValueError, "invalid successful"):
                verify_table(source, target)

    def test_failed_unit_not_a_clean_unit(self):
        rows = units(E / "heldout/onetbb.csv")
        row = next(iter(rows.values()))
        row["error"] = ""
        with self.assertRaisesRegex(ValueError, "unreported failure"):
            verify_table(rows, get("heldout/summary")["projects"]["onetbb"])

    def test_api_call_site_mandatory(self):
        from client_trees import by_source

        code = [
            "int observe(int x, int k, int out[4]) {",
            "f(x);",
            "out[0]=1;out[1]=k;out[2]=1;out[3]=x;",
            "}",
        ]
        self.assertEqual(by_source(code, ["f"])[1], [("f", 2)])
        with self.assertRaises(ValueError):
            by_source(code, ["g"])
        with self.assertRaises(ValueError):
            by_source(code[:-2], ["f"])

    def test_replay_excludes_duplicate_filenames(self):
        rows = units(E / "projects/libjpeg.csv")
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            stable_rows(rows)

    def test_group_selection(self):
        original = units(E / "heldout/rocksdb.csv")
        groups = choose(original, 2)
        self.assertEqual(len(groups), 4)
        self.assertEqual(choose(dict(reversed(list(original.items()))), 2), groups)
        with self.assertRaises(ValueError):
            choose(original, 0)

    def test_missing_or_reassigned_project_unit(self):
        full = units(E / "heldout/zstd.csv")
        changed = copy.deepcopy(full)
        key = next(iter(full))
        changed[key]["file"] = "different"
        with self.assertRaisesRegex(ValueError, "path changed"):
            compare(full, changed)
        del changed[key]
        with self.assertRaisesRegex(ValueError, "build entries changed"):
            compare(full, changed)

    def test_assembly_preserved_in_full_digest(self):
        rows = [
            dict(file=k, arguments=[k]) for k in ("a.c", "b.S", "c.cc", "d.s", "e.cpp")
        ]
        cc, asm = language_rows(rows)
        self.assertEqual((len(cc), len(asm)), (3, 2))
        record = dict(
            database_sha256=normalized(cc, self.dir),
            other_languages=dict(
                target_objects=5, full_database_sha256=normalized(rows, self.dir)
            ),
        )
        with patch("projects.select_target", return_value=rows):
            self.assertTrue(matches_database("any", self.dir, record))
            rows[1]["arguments"].append("-DEXTRA")
            self.assertFalse(matches_database("any", self.dir, record))


class BodyProjection(unittest.TestCase):
    def tree(self, *numbers):
        return [
            {"type": "Identifier", "name": "<binding.object.%s>" % n} for n in numbers
        ]

    def test_alias_topology(self):
        self.assertEqual(
            canonical(self.tree(1, 2, 2))[0], canonical(self.tree(4, 3, 3))[0]
        )
        self.assertNotEqual(
            canonical(self.tree(1, 1, 2))[0], canonical(self.tree(4, 3, 3))[0]
        )

    def test_string_and_names_preserved(self):
        for key, kind in (("value", "Literal"), ("name", "MemberAccess")):
            v = {"type": kind, key: "<binding.object.9>"}
            tree, aliases = canonical(v)
            self.assertEqual(tree, v)
            self.assertFalse(aliases)
        self.assertNotEqual(
            canonical({"type": "Identifier", "name": "user1"}),
            canonical({"type": "Identifier", "name": "user2"}),
        )

    def test_same_name_distinct_declaration_in_one_unit(self):
        def expr(id_, name="v"):
            return {
                "type": "Identifier",
                "name": name,
                "_meta": {"clangDeclarationId": id_},
            }

        self.assertEqual(clue(expr("a"), expr("b"))["field"], "clangDeclarationId")
        self.assertEqual(clue(expr("a", "x"), expr("b", "x"))["field"], "unresolved")
        self.assertEqual(clue(expr("a"), expr("a"))["field"], "unresolved")

        def local(id_):
            return [
                {"type": "VariableDeclaration", "_meta": {"clang": {"id": id_}}},
                expr(id_),
            ]

        self.assertEqual(clue(local("i"), local("j"))["field"], "unresolved")


class Trees(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.area = Path(self.tmp.name)
        self.rows = [{"file": "test.cpp"}]
        self.r = dict(
            entryId="id",
            sourceFile="test.cpp",
            status="no_syntax_errors",
            output="one.json",
            exitCode=0,
            diagnostics=0,
            conversionDiagnostics={},
            frontend=dict(actual="native"),
        )
        self.meta = dict(
            language="c-cpp",
            astBackend="clang",
            coverage="compilation_database_entries",
            total=1,
            completed=1,
            results=[self.r],
        )
        save(self.area / "one.json", dict(type="CompileUnit", body=[]))

    def run_check(self, backend="required"):
        save(self.area / "manifest.json", self.meta)
        return verify_manifest(self.area, self.rows, backend)

    def test_wrong_language_or_file(self):
        self.meta["language"] = "other"
        with self.assertRaises(ValueError):
            self.run_check()
        self.meta["language"] = "c-cpp"
        self.r["sourceFile"] = "other.cpp"
        with self.assertRaises(ValueError):
            self.run_check()

    def test_backend_contract(self):
        self.assertTrue(self.run_check()[0]["root"])
        self.r["frontend"]["actual"] = "cli-fallback"
        self.assertTrue(self.run_check("auto")[0]["root"])
        with self.assertRaises(ValueError):
            self.run_check()
        with self.assertRaises(ValueError):
            self.run_check("off")

    def test_status_mismatch(self):
        self.r["conversionDiagnostics"] = {"sample": 1}
        with self.assertRaises(ValueError):
            self.run_check()
        self.r["status"] = "partial_conversion"
        self.assertTrue(self.run_check()[0]["root"])

    def test_root_type(self):
        save(self.area / "one.json", dict(type="Sequence", body=[]))
        with self.assertRaises(ValueError):
            self.run_check()

    def test_output_reuse(self):
        self.meta["total"] = self.meta["completed"] = 2
        self.meta["results"].append(dict(self.r, entryId="other"))
        self.rows *= 2
        with self.assertRaisesRegex(ValueError, "reused"):
            self.run_check()


if __name__ == "__main__":
    unittest.main()
