#!/usr/bin/env python3
"""Unit tests for .github/scripts/repo_checks.py."""
from __future__ import annotations

import contextlib
import hashlib
import io
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import repo_checks as rc  # noqa: E402


class RepoChecksTests(unittest.TestCase):
    def setUp(self) -> None:
        self._orig_emit = rc.emit_annotation
        rc.emit_annotation = lambda *_args, **_kwargs: None
        self._tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self._tmp.name)
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.name", "ci-test"], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.email", "ci@example.com"], cwd=self.root, check=True)

    def tearDown(self) -> None:
        rc.emit_annotation = self._orig_emit
        self._tmp.cleanup()

    def write(self, rel: str, content: str | bytes) -> pathlib.Path:
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            p.write_bytes(content)
        else:
            p.write_text(content, encoding="utf-8")
        return p

    def git(self, *args: str) -> bytes:
        return subprocess.check_output(["git", *args], cwd=self.root)

    def commit(self) -> str:
        self.write(".githooks/check-public-boundary", "exit 0\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD").decode("ascii").rstrip("\n")

    def run_checks(self, event: str, base: str | None = None) -> int:
        args = ["--repo-root", str(self.root), "--event", event]
        if base is not None:
            args.extend(["--base", base])
        output = io.StringIO()
        with mock.patch.dict(os.environ, {"PATH": os.environ["PATH"]}, clear=True), \
                mock.patch.object(rc.urllib.request, "urlopen") as upstream, \
                mock.patch.object(rc, "emit_annotation") as emit, \
                contextlib.redirect_stdout(output):
            response = upstream.return_value.__enter__.return_value
            response.status = 200
            response.read.return_value = b'{"status":"identical"}'
            code = rc.main(args)
        self.urls = [call.args[0].full_url for call in upstream.call_args_list]
        self.annotations = [(c.args[0], c.kwargs.get("file")) for c in emit.call_args_list]
        self.report = output.getvalue()
        return code

    def test_public_boundary_chinese_paths(self) -> None:
        guard = SCRIPT_DIR.parents[1] / ".githooks/check-public-boundary"
        self.git("config", "core.quotePath", "true")
        for path, expected in (
            ("文档/说明.md", 0),
            ("文档/.env.example", 0),
            ("workstreams/dl-cross-language-research/占位.txt", 1),
            ("文档/.env", 1),
        ):
            fixture = self.write(path, "")
            self.git("add", "-f", "--", path)
            self.git("commit", "-qm", "boundary fixture")
            for target in ("--index", "HEAD"):
                with self.subTest(path=path, target=target):
                    result = subprocess.run(["bash", str(guard), target], cwd=self.root,
                                            capture_output=True, text=True)
                    self.assertEqual(result.returncode, expected, result.stderr)
            fixture.unlink()
            self.git("add", "-u")

    def test_git_diff_preserves_exact_paths(self) -> None:
        self.git("config", "core.quotePath", "true")
        self.write("existing", "ok")
        base = self.commit()
        names = ["中文 文件.json", 'a"b.md', "line\nbreak.md", " leading", "trailing ", "a b"]
        for name in names:
            self.write(name, "bad")
        self.commit()
        self.assertCountEqual(rc.get_changed_files(self.root, base, "HEAD"), names)

    def test_git_diff_round_trips_non_utf8_bytes(self) -> None:
        # Stage directly: some filesystems cannot create this name on disk.
        self.write("existing", "ok")
        base = self.commit()
        blob = self.git("rev-parse", "HEAD:existing").rstrip(b"\n")
        name = b"raw-\xff.txt"
        self.git("update-index", "--add", "--cacheinfo", os.fsdecode(b"100644," + blob + b"," + name))
        self.git("commit", "-qm", "raw name")
        self.assertEqual([os.fsencode(p) for p in rc.get_changed_files(self.root, base, "HEAD")], [name])

    def test_old_manifest_on_delete_rename_and_type_change(self) -> None:
        self.git("config", "diff.renames", "true")
        for folder in ("deleted", "moved", "typed"):
            data = self.write(f"{folder}/item.json", folder)
            digest = hashlib.sha256(data.read_bytes()).hexdigest()
            self.write(f"{folder}/SHA256SUMS", f"{digest}  item.json\n")
        base = self.commit()
        (self.root / "deleted/item.json").unlink()
        (self.root / "moved/item.json").rename(self.root / "new.json")
        typed = self.root / "typed/item.json"
        typed.unlink()
        typed.symlink_to("missing")
        self.commit()
        self.assertEqual(self.run_checks("pull_request", base), 1)
        self.assertCountEqual(self.annotations, [
            ("error", "deleted/SHA256SUMS"), ("error", "moved/SHA256SUMS"),
            ("error", "typed/SHA256SUMS"), ("error", "new.json"),
        ])

    def set_gitlink(self, path: str, digit: str) -> None:
        # Empty checkout keeps git add -A from deleting the synthetic gitlink.
        (self.root / path).mkdir(exist_ok=True)
        self.git("update-index", "--add", "--cacheinfo", f"160000,{digit * 40},{path}")

    def module_fixture(self) -> str:
        self.write(".gitmodules", "".join(
            f'[submodule "{name}"]\n path = {name}\n url = https://github.com/example/{name}.git\n'
            for name in ("engine", "uast")
        ))
        self.set_gitlink("engine", "1")
        self.set_gitlink("uast", "2")
        return self.commit()

    def test_pr_gitmodules_only_checks_all(self) -> None:
        base = self.module_fixture()
        self.git("config", "-f", ".gitmodules", "submodule.engine.branch", "next")
        self.commit()
        self.assertEqual(self.run_checks("pull_request", base), 0, self.report)
        self.assertCountEqual(self.urls, [
            "https://api.github.com/repos/example/engine/compare/next..." + "1" * 40,
            "https://api.github.com/repos/example/uast/compare/main..." + "2" * 40,
        ])

    def test_pr_only_queries_changed_gitlink(self) -> None:
        base = self.module_fixture()
        self.write("notes.txt", "ok")
        docs = self.commit()
        self.assertEqual(self.run_checks("pull_request", base), 0, self.report)
        self.assertEqual(self.urls, [])
        self.set_gitlink("engine", "3")
        self.commit()
        self.assertEqual(self.run_checks("pull_request", docs), 0, self.report)
        self.assertEqual(self.urls, ["https://api.github.com/repos/example/engine/compare/main..." + "3" * 40])

    def test_pr_paired_removal(self) -> None:
        base = self.module_fixture()
        for path in ("engine", "uast"):
            (self.root / path).rmdir()
        (self.root / ".gitmodules").unlink()
        self.commit()
        self.assertEqual(self.run_checks("pull_request", base), 0, self.report)
        self.assertEqual(self.urls, [])

    def test_pr_invalid_gitmodules_fails(self) -> None:
        base = self.module_fixture()
        for config in ('[submodule "engine"]\n path = engine\n', '[broken\n', None):
            with self.subTest(config=config):
                if config is None:
                    (self.root / ".gitmodules").unlink()
                else:
                    self.write(".gitmodules", config)
                self.commit()
                self.assertEqual(self.run_checks("pull_request", base), 1, self.report)

    def test_dispatch_scans_tracked_head(self) -> None:
        self.module_fixture()
        self.write("中文 文件.json", "{")
        self.write("notes.txt", "/home/alice_dev/build/")
        self.write("rep/SHA256SUMS", "0" * 64 + "  missing\n")
        self.write("big.bin", b"\0" * (rc.LARGE_FILE_WARN_BYTES + 1))
        self.commit()
        self.assertEqual(self.run_checks("workflow_dispatch"), 1, self.report)
        self.assertCountEqual(self.annotations, [
            ("error", "中文 文件.json"), ("error", "notes.txt"),
            ("error", "rep/SHA256SUMS"), ("warning", "big.bin"),
        ])
        self.assertEqual(len(self.urls), 2)
        self.assertRegex(self.report, r"(?i)\b(full|all tracked)\b")

    def test_dispatch_ignores_untracked_files(self) -> None:
        self.write("tracked.txt", "ok")
        self.commit()
        self.write("bad.json", "{")
        self.write("broken.md", "[missing](gone)")
        self.write("SHA256SUMS", "malformed")
        self.assertEqual(self.run_checks("workflow_dispatch"), 0, self.report)
        self.assertEqual(self.annotations, [])

    def test_dispatch_and_push_fallback_catch_historical_link(self) -> None:
        self.write("旧文档.md", "[missing](gone.md)")
        self.commit()
        self.write("recent.txt", "ok")
        self.commit()
        for event, base in (("workflow_dispatch", None), ("push", None),
                            ("push", "0" * 40), ("push", "f" * 40)):
            with self.subTest(event=event, base=base):
                self.assertEqual(self.run_checks(event, base), 1, self.report)
                self.assertEqual(self.annotations, [("error", "旧文档.md")])
                self.assertRegex(self.report, r"(?i)\b(full|all tracked)\b")

    def test_normal_pr_and_push_are_incremental(self) -> None:
        self.write("history/broken.md", "[missing](gone.md)")
        self.write("history/SHA256SUMS", "malformed")
        self.write("history/bad.json", "{")
        base = self.commit()
        self.write("recent.json", "{")
        self.commit()
        for event in ("pull_request", "push"):
            with self.subTest(event=event):
                self.assertEqual(self.run_checks(event, base), 1, self.report)
                self.assertEqual(self.annotations, [("error", "recent.json")])

    def test_sanitization_and_json(self) -> None:
        self.write("ok.md", "Use `/Users/user/project` or `/home/workspace/app` or `/opt/homebrew/opt/llvm`.\n")
        self.write("leak.md", "Built under /Users/alice_dev/src/yasa\n")
        self.write("good.json", '{"a": 1}\n')
        self.write("bad.json", '{"a": }\n')
        self.write("bin.dat", b"\x00\x01/Users/alice_dev/secret")

        res_ok = rc.check_sanitization_and_json(self.root, ["ok.md", "good.json", "bin.dat"], set())
        self.assertEqual(res_ok.status, "PASS", res_ok.errors)

        res_bad = rc.check_sanitization_and_json(self.root, ["leak.md", "bad.json"], set())
        self.assertEqual(res_bad.status, "FAIL")
        self.assertEqual(len(res_bad.errors), 2)

    def test_markdown_links_and_code_fences(self) -> None:
        self.write("docs/target.md", "# Target\n")
        self.write("docs/中文 文件.md", "# CN\n")
        self.write(
            "docs/guide.md",
            "\n".join([
                "Valid [doc](target.md#sec) and [cn](%E4%B8%AD%E6%96%87%20%E6%96%87%E4%BB%B6.md).",
                "Cross-submodule [engine](../engine/README.md) is skipped.",
                "External [gh](https://github.com/example/repo) and inline `[fake](missing1.md)`.",
                "```markdown",
                "[fenced](missing2.md)",
                "```",
            ]) + "\n",
        )
        res_ok = rc.check_markdown_links(self.root, ["docs/guide.md"], {"engine", "uast"})
        self.assertEqual(res_ok.status, "PASS", res_ok.errors)

        self.write("docs/broken.md", "See [missing](no-such-file.md).\n")
        res_bad = rc.check_markdown_links(self.root, ["docs/broken.md"], {"engine"})
        self.assertEqual(res_bad.status, "FAIL")
        self.assertEqual(len(res_bad.errors), 1)

    def test_sha256sums_both_layouts(self) -> None:
        # Layout 1: SHA256SUMS in report root
        a = self.write("rep/a.txt", "hello\n")
        h_a = hashlib.sha256(a.read_bytes()).hexdigest()
        self.write("rep/SHA256SUMS", f"{h_a}  a.txt\n")

        # Layout 2: evidence/SHA256SUMS with entries prefixed by evidence/
        b = self.write("val/evidence/b.csv", "x,y\n1,2\n")
        h_b = hashlib.sha256(b.read_bytes()).hexdigest()
        self.write("val/evidence/SHA256SUMS", f"{h_b}  evidence/b.csv\n")

        res_ok = rc.check_sha256sums(self.root, ["rep/a.txt", "val/evidence/b.csv"])
        self.assertEqual(res_ok.status, "PASS", res_ok.errors)

        # Tamper with a.txt without updating SHA256SUMS
        self.write("rep/a.txt", "tampered\n")
        res_bad = rc.check_sha256sums(self.root, ["rep/a.txt"])
        self.assertEqual(res_bad.status, "FAIL")
        self.assertEqual(len(res_bad.errors), 1)

    def test_large_file_warning_only(self) -> None:
        self.write("small.txt", "ok")
        self.write("big.bin", b"\x00" * 2048)

        res_ok = rc.check_large_files(self.root, ["small.txt"], set(), warn_bytes=1024)
        self.assertEqual(res_ok.status, "PASS")

        res_warn = rc.check_large_files(self.root, ["big.bin"], set(), warn_bytes=1024)
        self.assertEqual(res_warn.status, "WARN")
        self.assertEqual(len(res_warn.errors), 0)
        self.assertEqual(len(res_warn.warnings), 1)

    def test_submodule_status_tiers(self) -> None:
        self.write(
            ".gitmodules",
            '[submodule "engine"]\n\tpath = engine\n\turl = https://github.com/JarvisDing-sdu/yasa-engine.git\n\tbranch = main\n',
        )
        # Create a fake gitlink entry in index & commit
        fake_sha = "1" * 40
        subprocess.run(
            ["git", "update-index", "--add", "--cacheinfo", f"160000,{fake_sha},engine"],
            cwd=self.root,
            check=True,
        )
        subprocess.run(["git", "add", ".gitmodules"], cwd=self.root, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=self.root, check=True)

        # 1. On main (identical / behind) -> PASS
        res_pass = rc.check_submodules(self.root, ["engine"], api_get=lambda _u, _t: (200, {"status": "behind"}))
        self.assertEqual(res_pass.status, "PASS")

        # 2. Exists upstream, not merged into main (ahead / diverged) -> WARN
        res_warn = rc.check_submodules(self.root, ["engine"], api_get=lambda _u, _t: (200, {"status": "ahead"}))
        self.assertEqual(res_warn.status, "WARN")
        self.assertEqual(len(res_warn.errors), 0)

        # 3. Missing upstream (404) -> FAIL
        res_fail = rc.check_submodules(self.root, ["engine"], api_get=lambda _u, _t: (404, {"message": "Not Found"}))
        self.assertEqual(res_fail.status, "FAIL")
        self.assertEqual(len(res_fail.errors), 1)

        # 4. Unchanged on PR -> SKIP
        res_skip = rc.check_submodules(self.root, ["README.md"], check_all=False)
        self.assertEqual(res_skip.status, "SKIP")


if __name__ == "__main__":
    unittest.main()
