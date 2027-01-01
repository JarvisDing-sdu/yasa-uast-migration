#!/usr/bin/env python3
"""Unit tests for .github/scripts/repo_checks.py."""
from __future__ import annotations

import hashlib
import pathlib
import subprocess
import sys
import tempfile
import unittest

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
