"""Pack the self-contained internal review copy with the frozen C11 dependency."""

import argparse
import csv
import io
import json
from pathlib import Path
import tempfile
import subprocess as sp
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo
from family import Bank, ROOT, ORIGINAL, sha
from verify_evidence import audit_editions, ensure
from review import render

PARENT = ROOT.parents[2]
PAPER = ("exam.zip", "review.zip", "key.json", "verification.json", "SHA256SUMS")
README = """# C 和 C++ 语言语义评测 · 评审方资料

先在本地解压整个目录，打开 [复核页](workstreams/c-family/xast-values/dist/复核.html)。
阅读 [结果与边界](workstreams/c-family/xast-values/RESULTS.md) 和 [复现说明](workstreams/c-family/xast-values/REPRODUCE.md)。
在 workstreams/c-family/xast-values 下运行评分命令。旁边的 C11 v2 文件是依赖，请保留相对位置。

本包包含答案和题号密钥。给答题方只发 [exam.zip](workstreams/c-family/xast-values/dist/v1/exam.zip)。
仅检查固定输入域的返回值依赖。未附第三方库源码、编译工具链或 Engine，也未提供官方认证结果。
"""


def members():
    result = {"README.md": README.encode()}
    for root in [ORIGINAL, ROOT]:
        for path in sorted(root.rglob("*")):
            rel = path.relative_to(root)
            if any(
                part in {".ruff_cache", "dist", "__pycache__", ".git"}
                for part in rel.parts
            ):
                continue
            if not path.is_file():
                continue
            ensure(
                not path.is_symlink()
                and (
                    path.suffix
                    in {
                        ".c",
                        ".cpp",
                        ".h",
                        ".hpp",
                        ".py",
                        ".md",
                        ".csv",
                        ".json",
                        ".html",
                        ".patch",
                        ".inc",
                        ".def",
                    }
                    or path.name in {".gitignore", ".gitattributes", ".clang-format"}
                ),
                "unexpected member: " + str(rel),
            )
            result[path.relative_to(PARENT).as_posix()] = path.read_bytes()
    for name in ["复核.html", *["v1/" + v for v in PAPER]]:
        file = ROOT / "dist" / name
        result[file.relative_to(PARENT).as_posix()] = file.read_bytes()
    checksum = "".join(
        sha(data) + "  " + name + "\n" for name, data in sorted(result.items())
    )
    result["CHECKSUMS.sha256"] = checksum.encode()
    return result


def create(dest, files):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(dest, "x", ZIP_DEFLATED) as z:
        for name, data in sorted(files.items()):
            h = ZipInfo(name, (2026, 12, 16, 0, 0, 0))
            h.create_system = 3
            h.external_attr = 0o100644 << 16
            z.writestr(h, data, compress_type=ZIP_DEFLATED, compresslevel=9)


def verify(dest, files):
    with ZipFile(dest) as z:
        ensure(z.namelist() == sorted(files), "unexpected members")
        for name, data in files.items():
            ensure(z.read(name) == data, "wrong content " + name)
    return sha(dest.read_bytes())


def paper_test(root):
    """Test the CLI using only the delivered exam template, without a Python SDK."""
    folder = root / "dist/v1"
    with ZipFile(folder / "exam.zip") as z:
        template = list(csv.DictReader(io.StringIO(z.read("predictions.csv").decode())))
        cpp = {
            Path(name).stem
            for name in z.namelist()
            if name.startswith("src/") and name.endswith(".cpp")
        }
    ensure(len(template) == 1600 and len(cpp) == 800, "bad returned template")

    def submit(name, rows, options=()):
        file = root / (name + ".csv")
        with file.open("w", encoding="utf8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["id", "prediction"])
            writer.writerows(rows)
        return sp.run(
            [
                sys.executable,
                "-B",
                "assess.py",
                "score",
                file,
                "--key",
                folder / "key.json",
                *options,
            ],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=45,
        )

    answers = [(r["id"], "T") for r in template]
    result = submit("constant", answers, ["--markdown", "output.md"])
    ensure(
        result.returncode == 0 and (root / "output.md").is_file(),
        "could not grade an anonymous answer sheet",
    )
    data = json.loads(result.stdout)
    ensure(
        data["overall"]["recall"] == 1
        and data["overall"]["accuracy"] == 0.5
        and data["overall"]["pairs_passed"] == 0
        and len(data["errors"]) == 800,
        "constant T control failed",
    )
    partial = submit(
        "cpp-only", [(name, "F") for name in sorted(cpp)], ["--language", "cpp"]
    )
    ensure(partial.returncode == 0, "C++ only answer sheet rejected")
    summary = json.loads(partial.stdout)
    ensure(
        summary["overall"]["precision"] is None
        and summary["overall"]["pairs"] == 400
        and all(err["source"].endswith(".cpp") for err in summary["errors"]),
        "C++ only control failed",
    )
    missing = submit("incomplete", answers[:-1])
    ensure(
        missing.returncode == 2 and "missing 1 " in missing.stderr,
        "incomplete submission accepted",
    )
    print(
        "ok anonymous grading, language scope and rejection of missing rows", flush=True
    )


def smoke_test(dest):
    # The contents and exact member names are verified immediately before unpacking.
    verify(dest, members())
    with tempfile.TemporaryDirectory(prefix="family-package-") as workspace:
        with ZipFile(dest) as z:
            z.extractall(workspace)
        root = Path(workspace) / ROOT.relative_to(PARENT)
        paper_test(root)
        for args in [
            ["assess.py", "check"],
            ["assess.py", "verify", "evidence"],
            ["-m", "unittest"],
            ["verify_evidence.py", "--package", "dist/v1"],
            ["verify_more.py"],
            ["matrix.py", "--check"],
            ["review.py", "dist/review-test.html"],
        ]:
            sp.run(
                [sys.executable, "-B", *args],
                cwd=root,
                check=True,
                timeout=180,
                stdout=sp.DEVNULL,
            )
            print("ok", " ".join(args), flush=True)
        ensure(
            (root / "dist/复核.html").read_bytes()
            == (root / "dist/review-test.html").read_bytes(),
            "non-portable HTML",
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument(
        "--check",
        action="store_true",
        help="Validate current release against an existing ZIP",
    )
    p.add_argument(
        "--smoke",
        action="store_true",
        help="Recheck an extracted copy without an Engine",
    )
    a = p.parse_args()
    b = Bank.load()
    b.check()
    audit_editions(b, ROOT / "dist/v1")
    ensure(
        (ROOT / "dist/复核.html").read_bytes() == render(b).encode(),
        "stale offline view",
    )
    files = members()
    if not a.check:
        create(a.out, files)
    checksum = verify(a.out, files)
    if a.smoke:
        smoke_test(a.out)
    print(a.out, len(files), a.out.stat().st_size, checksum)


if __name__ == "__main__":
    main()
