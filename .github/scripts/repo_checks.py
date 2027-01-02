#!/usr/bin/env python3
"""Lightweight repository integrity checks for yasa-uast-migration CI.

Checks implemented (std-lib only, Python 3.9+):
  1. Public boundary guard (.githooks/check-public-boundary)
  2. Submodule pointer reachability & upstream main merge status
  3. Incremental path sanitization & JSON syntax validation
  4. Incremental Markdown relative link validation
  5. SHA256SUMS integrity verification for touched directories
  6. Large file (>10 MiB) warning for added/modified files (non-blocking)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Callable, Iterable, Sequence

LARGE_FILE_WARN_BYTES = 10 * 1024 * 1024  # 10 MiB

BINARY_EXTENSIONS = frozenset({
    ".7z", ".a", ".bin", ".bmp", ".bz2", ".class", ".dll", ".dylib", ".exe",
    ".gif", ".gz", ".ico", ".jar", ".jpeg", ".jpg", ".lz4", ".o", ".obj",
    ".pdf", ".png", ".pyc", ".so", ".tar", ".tgz", ".wasm", ".webp", ".whl",
    ".xz", ".zip", ".zst",
})

# Generic documentation placeholders that should not trigger personal-path errors.
ALLOWED_PATH_PLACEHOLDERS = frozenset({
    "example",
    "name",
    "runner",
    "ubuntu",
    "user",
    "username",
    "workspace",
    "xxx",
    "your-user",
    "your_user",
    "yourname",
})

PERSONAL_PATH_RE = re.compile(r"(?<![A-Za-z0-9_])/(Users|home)/([A-Za-z0-9._-]+)/")
MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
INLINE_CODE_RE = re.compile(r"`[^`]*`")
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
GITHUB_URL_RE = re.compile(
    r"^(?:https://github\.com/|git@github\.com:)([^/]+)/([^/]+?)(?:\.git)?/?$"
)

# Files that intentionally contain synthetic path patterns for testing/matching.
SANITIZATION_SKIP_PATHS = frozenset({
    ".github/scripts/repo_checks.py",
    ".github/scripts/test_repo_checks.py",
})


@dataclass
class CheckResult:
    name: str
    status: str = "PASS"  # PASS | WARN | FAIL | SKIP
    summary: str = ""
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def add_error(self, msg: str, file: str | None = None, line: int | None = None) -> None:
        self.errors.append(msg)
        self.status = "FAIL"
        emit_annotation("error", msg, file=file, line=line)

    def add_warning(self, msg: str, file: str | None = None, line: int | None = None) -> None:
        self.warnings.append(msg)
        if self.status == "PASS":
            self.status = "WARN"
        emit_annotation("warning", msg, file=file, line=line)


def emit_annotation(level: str, msg: str, file: str | None = None, line: int | None = None) -> None:
    if os.environ.get("GITHUB_ACTIONS") == "true":
        parts = []
        if file:
            prop = file.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
            parts.append("file=" + prop.replace(":", "%3A").replace(",", "%2C"))
        if line is not None:
            parts.append(f"line={line}")
        meta = (" " + ",".join(parts)) if parts else ""
        safe = msg.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print(f"::{level}{meta}::{safe}", flush=True)
    else:
        loc = f"{file}:{line}: " if file and line is not None else (f"{file}: " if file else "")
        print(f"[{level.upper()}] {loc}{msg}", flush=True)


def run_git(repo_root: pathlib.Path, args: Sequence[str], check: bool = True) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(["git", *args], cwd=repo_root, capture_output=True, check=check)


def git_records(repo_root: pathlib.Path, args: Sequence[str]) -> list[str]:
    # Decode only after splitting: text mode would normalize CR/LF in paths.
    return [os.fsdecode(raw) for raw in run_git(repo_root, args).stdout.split(b"\0") if raw]


def read_tree(repo_root: pathlib.Path, ref: str) -> tuple[set[str], dict[str, str]]:
    tracked: set[str] = set()
    gitlinks: dict[str, str] = {}
    for record in git_records(repo_root, ["ls-tree", "-rz", ref]):
        meta, path = record.split("\t", 1)
        tracked.add(path)
        if meta.startswith("160000 commit "):
            gitlinks[path] = meta.split()[2]
    return tracked, gitlinks


def get_changed_files(repo_root: pathlib.Path, base: str | None, head: str) -> list[str]:
    if not base or set(base) == {"0"}:
        return []
    # Treat moves as deletion + addition so both directories are checked.
    return git_records(repo_root, ["diff", "--name-only", "-z", "--no-renames", base, head, "--"])


def parse_gitmodules(repo_root: pathlib.Path, ref: str) -> list[dict[str, str]]:
    modules: dict[str, dict[str, str]] = {}
    for record in git_records(repo_root, ["config", "--blob", f"{ref}:.gitmodules", "-z", "--list"]):
        key, _, value = record.partition("\n")
        if not key.startswith("submodule."):
            continue
        name, _, field_name = key[len("submodule."):].rpartition(".")
        mod = modules.setdefault(name, {})
        if field_name in ("path", "url", "branch"):
            mod[field_name] = value
    for name, mod in modules.items():
        if not name or not mod.get("path") or not mod.get("url"):
            raise ValueError(f"Submodule '{name}' requires a name, path and URL")
    return list(modules.values())


def default_api_get(url: str, token: str | None) -> tuple[int, dict]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "yasa-uast-migration-ci",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            return resp.status, json.loads(body) if body else {}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            payload = json.loads(body) if body else {}
        except json.JSONDecodeError:
            payload = {"message": body}
        return exc.code, payload


def check_public_boundary(repo_root: pathlib.Path, ref: str = "HEAD") -> CheckResult:
    res = CheckResult(name="Public boundary guard")
    script = repo_root / ".githooks" / "check-public-boundary"
    if not script.exists():
        res.add_error("Missing .githooks/check-public-boundary")
        return res
    proc = subprocess.run(
        ["bash", str(script), ref],
        cwd=repo_root,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip() or f"exit code {proc.returncode}"
        res.add_error(f"Boundary guard failed: {detail}")
    else:
        res.summary = f"Tree {ref} passed .githooks/check-public-boundary"
    return res


def check_submodules(
    repo_root: pathlib.Path,
    changed_files: Iterable[str],
    check_all: bool = False,
    ref: str = "HEAD",
    token: str | None = None,
    api_get: Callable[[str, str | None], tuple[int, dict]] = default_api_get,
    tree: tuple[set[str], dict[str, str]] | None = None,
) -> CheckResult:
    res = CheckResult(name="Submodule pointers")
    tracked, gitlinks = tree or read_tree(repo_root, ref)
    changed_set = set(changed_files)
    check_all = check_all or ".gitmodules" in changed_set
    try:
        modules = parse_gitmodules(repo_root, ref) if ".gitmodules" in tracked else []
    except (subprocess.CalledProcessError, ValueError) as exc:
        res.add_error(f"Invalid .gitmodules: {exc}", file=".gitmodules")
        return res
    configured = {m["path"] for m in modules}
    if len(configured) != len(modules):
        res.add_error("Duplicate submodule path", file=".gitmodules")
    for path in sorted(gitlinks.keys() - configured):
        if check_all or path in changed_set:
            res.add_error(f"Missing .gitmodules entry for gitlink '{path}'", file=path)
    if res.errors:
        return res
    targets = [m for m in modules if check_all or m["path"] in changed_set]
    if not targets:
        res.status = "SKIP"
        res.summary = "No submodule pointer changes in this diff"
        return res

    checked: list[str] = []
    for mod in targets:
        path = mod["path"]
        url = mod["url"]
        branch = mod.get("branch", "main")
        sha = gitlinks.get(path)
        if not sha:
            res.add_error(f"Could not read gitlink commit for submodule '{path}' at {ref}", file=path)
            continue
        match = GITHUB_URL_RE.match(url)
        if not match:
            res.add_warning(f"Skipping non-GitHub submodule URL for '{path}': {url}", file=path)
            continue
        owner, repo = match.group(1), match.group(2)
        compare_url = f"https://api.github.com/repos/{owner}/{repo}/compare/{urllib.parse.quote(branch, safe='')}...{sha}"
        try:
            code, payload = api_get(compare_url, token)
        except Exception as exc:  # noqa: BLE001
            res.add_error(f"Failed querying upstream {owner}/{repo} for '{path}'@{sha[:7]}: {exc}", file=path)
            continue

        if code in (404, 422):
            res.add_error(
                f"Submodule '{path}' points to {sha[:12]}, which was not found in {owner}/{repo} "
                f"(did you forget to push the submodule commit?).",
                file=path,
            )
        elif code != 200:
            msg = payload.get("message", f"HTTP {code}")
            res.add_error(f"GitHub API error checking '{path}'@{sha[:7]} in {owner}/{repo}: {msg}", file=path)
        else:
            status = payload.get("status", "")
            if status in ("identical", "behind"):
                checked.append(f"`{path}@{sha[:7]}` on `{owner}/{repo}@{branch}`")
            else:
                res.add_warning(
                    f"Submodule '{path}' points to {sha[:12]} in {owner}/{repo}, which exists upstream "
                    f"but is not yet merged into '{branch}' (compare status: {status}). "
                    f"Merge the component PR into {owner}/{repo}@{branch} before merging this PR.",
                    file=path,
                )
                checked.append(f"`{path}@{sha[:7]}` (upstream, not on `{branch}`)")

    if not res.errors:
        res.summary = ", ".join(checked) if checked else "Verified"
    return res


def is_binary_file(path: pathlib.Path) -> bool:
    if path.suffix.lower() in BINARY_EXTENSIONS:
        return True
    try:
        with path.open("rb") as fh:
            chunk = fh.read(8192)
        return b"\x00" in chunk
    except OSError:
        return True


def check_sanitization_and_json(
    repo_root: pathlib.Path,
    changed_files: Iterable[str],
    submodule_paths: set[str],
) -> CheckResult:
    res = CheckResult(name="Path sanitization & JSON syntax")
    checked_text = 0
    checked_json = 0

    for rel in changed_files:
        if rel in submodule_paths:
            continue
        p = repo_root / rel
        if not p.is_file():
            continue
        if rel == "config/local-tools.env":
            res.add_error("Local environment file config/local-tools.env must not be committed.", file=rel)
            continue
        if is_binary_file(p):
            continue

        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            text = p.read_text(encoding="utf-8", errors="replace")

        if rel not in SANITIZATION_SKIP_PATHS:
            checked_text += 1
            for lineno, line in enumerate(text.splitlines(), 1):
                for m in PERSONAL_PATH_RE.finditer(line):
                    user_seg = m.group(2)
                    if user_seg.lower() in ALLOWED_PATH_PLACEHOLDERS:
                        continue
                    res.add_error(
                        f"Possible local absolute path '/{m.group(1)}/{user_seg}/' found; "
                        f"replace with a relative path or placeholder (e.g. <workspace> or $WORK).",
                        file=rel,
                        line=lineno,
                    )
                    break  # one error per line is enough

        if p.suffix.lower() == ".json":
            checked_json += 1
            try:
                json.loads(text)
            except json.JSONDecodeError as exc:
                res.add_error(f"Invalid JSON: {exc.msg} (col {exc.colno})", file=rel, line=exc.lineno)

    if not res.errors:
        res.summary = f"Scanned {checked_text} text file(s), validated {checked_json} JSON file(s)"
    return res


def extract_markdown_links(text: str) -> list[tuple[int, str]]:
    """Return list of (1-based line number, raw link target) outside fenced & inline code."""
    results: list[tuple[int, str]] = []
    in_fence = False
    fence_char = ""
    fence_len = 0

    for lineno, line in enumerate(text.splitlines(), 1):
        m = FENCE_RE.match(line)
        if m:
            marker = m.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
                continue
            if marker[0] == fence_char and len(marker) >= fence_len and line.strip() == marker:
                in_fence = False
                continue
        if in_fence:
            continue

        stripped = INLINE_CODE_RE.sub("", line)
        for lm in MD_LINK_RE.finditer(stripped):
            raw = lm.group(1).strip()
            if not raw:
                continue
            if raw.startswith("<") and ">" in raw:
                raw = raw[1:raw.index(">")].strip()
            else:
                # Strip optional link title: (path "title") or (path 'title')
                raw = raw.split()[0]
            results.append((lineno, raw))
    return results


def check_markdown_links(
    repo_root: pathlib.Path,
    changed_files: Iterable[str],
    submodule_paths: set[str],
) -> CheckResult:
    res = CheckResult(name="Markdown relative links")
    root_resolved = repo_root.resolve()
    sub_roots = [(root_resolved / sp).resolve() for sp in submodule_paths]

    md_count = 0
    link_count = 0
    skipped_sub = 0

    for rel in changed_files:
        if not rel.lower().endswith(".md") or rel in submodule_paths:
            continue
        p = repo_root / rel
        if not p.is_file():
            continue
        md_count += 1
        text = p.read_text(encoding="utf-8", errors="replace")
        for lineno, raw in extract_markdown_links(text):
            if raw.startswith(("#", "http://", "https://", "mailto:", "tel:", "data:")):
                continue
            path_part = raw.split("#", 1)[0].split("?", 1)[0]
            if not path_part:
                continue
            decoded = urllib.parse.unquote(path_part)
            link_count += 1
            resolved = (p.parent / decoded).resolve()

            # Allow cross-submodule links since CI runs without recursive submodule checkout.
            if any(resolved == sr or sr in resolved.parents for sr in sub_roots):
                skipped_sub += 1
                continue

            if resolved != root_resolved and root_resolved not in resolved.parents:
                res.add_error(f"Link '{raw}' resolves outside repository root.", file=rel, line=lineno)
                continue

            if not resolved.exists():
                rel_missing = resolved.relative_to(root_resolved).as_posix()
                res.add_error(
                    f"Broken relative link '{raw}' (target '{rel_missing}' does not exist).",
                    file=rel,
                    line=lineno,
                )

    if not res.errors:
        extra = f", {skipped_sub} cross-submodule skipped" if skipped_sub else ""
        res.summary = f"Checked {link_count} link(s) across {md_count} Markdown file(s){extra}"
    return res


def resolve_sha256sums_base(sf: pathlib.Path, entries: list[tuple[str, str]]) -> pathlib.Path:
    """Resolve base directory for SHA256SUMS (supports evidence/SHA256SUMS with evidence/... entries)."""
    if entries and sf.parent.name == "evidence":
        first_rel = entries[0][1]
        if first_rel.startswith("evidence/") and not (sf.parent / first_rel).exists():
            if (sf.parent.parent / first_rel).exists():
                return sf.parent.parent
    return sf.parent


def parse_sha256sums_file(sf: pathlib.Path) -> tuple[list[tuple[str, str]], list[str]]:
    entries: list[tuple[str, str]] = []
    bad_lines: list[str] = []
    for lineno, raw in enumerate(sf.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        parts = line.split(None, 1)
        if len(parts) != 2 or not re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
            bad_lines.append(f"line {lineno}: malformed entry '{raw}'")
            continue
        rel = parts[1].lstrip("*")
        if rel.startswith("./"):
            rel = rel[2:]
        entries.append((parts[0].lower(), rel))
    return entries, bad_lines


def check_sha256sums(
    repo_root: pathlib.Path,
    changed_files: Iterable[str],
    check_all: bool = False,
    tracked: set[str] | None = None,
) -> CheckResult:
    res = CheckResult(name="SHA256SUMS integrity")
    root_resolved = repo_root.resolve()
    # Keep the original directory even if a file became a symlink.
    changed_paths = {root_resolved / rel for rel in changed_files}
    if tracked is None:
        candidates = root_resolved.rglob("SHA256SUMS")
    else:
        candidates = (root_resolved / rel for rel in tracked if rel.rpartition("/")[2] == "SHA256SUMS")
    sum_files = sorted(
        p for p in candidates
        if ".git" not in p.relative_to(root_resolved).parts and p.is_file()
    )

    verified_files = 0
    verified_entries = 0

    for sf in sum_files:
        sf_rel = sf.relative_to(root_resolved).as_posix()
        entries, bad_lines = parse_sha256sums_file(sf)
        base_dir = resolve_sha256sums_base(sf, entries)

        touched = check_all or sf in changed_paths or any(
            cp == base_dir or base_dir in cp.parents for cp in changed_paths
        )
        if not touched:
            continue

        verified_files += 1
        for bad in bad_lines:
            res.add_error(f"Malformed SHA256SUMS entry ({bad})", file=sf_rel)

        for expected_hex, rel_target in entries:
            target = (base_dir / rel_target).resolve()
            if not target.is_file():
                res.add_error(f"Missing file listed in {sf_rel}: '{rel_target}'", file=sf_rel)
                continue
            h = hashlib.sha256()
            with target.open("rb") as fh:
                for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                    h.update(chunk)
            got_hex = h.hexdigest()
            if got_hex != expected_hex:
                res.add_error(
                    f"SHA-256 mismatch for '{rel_target}' in {sf_rel}: expected {expected_hex[:12]}..., got {got_hex[:12]}...",
                    file=sf_rel,
                )
            else:
                verified_entries += 1

    if verified_files == 0:
        res.status = "SKIP"
        res.summary = "No SHA256SUMS directories touched in this diff"
    elif not res.errors:
        res.summary = f"Verified {verified_entries} file checksum(s) across {verified_files} SHA256SUMS manifest(s)"
    return res


def check_large_files(
    repo_root: pathlib.Path,
    changed_files: Iterable[str],
    submodule_paths: set[str],
    warn_bytes: int = LARGE_FILE_WARN_BYTES,
) -> CheckResult:
    res = CheckResult(name="Large file warning (>10 MiB)")
    scanned = 0
    flagged = 0
    warn_mib = warn_bytes / (1024 * 1024)

    for rel in changed_files:
        if rel in submodule_paths:
            continue
        p = repo_root / rel
        if not p.is_file():
            continue
        scanned += 1
        sz = p.stat().st_size
        if sz > warn_bytes:
            flagged += 1
            size_mib = sz / (1024 * 1024)
            res.add_warning(
                f"Added/modified file is {size_mib:.2f} MiB (exceeds {warn_mib:.0f} MiB warning threshold). "
                f"Consider attaching bulky archives to a GitHub Release and committing only lightweight summaries + SHA256SUMS.",
                file=rel,
            )

    if flagged == 0:
        res.summary = f"Checked {scanned} file(s), none exceed {warn_mib:.0f} MiB"
    else:
        res.summary = f"{flagged} file(s) exceed {warn_mib:.0f} MiB (warning only)"
    return res


def write_step_summary(results: list[CheckResult], event: str, scope: str, path_count: int) -> None:
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    icon = {"PASS": "PASS", "WARN": "WARN", "FAIL": "FAIL", "SKIP": "SKIP"}
    lines = [
        "## Repository Checks Summary",
        "",
        f"- **Event**: `{event}` | **Scope**: {scope} | **Paths**: `{path_count}`",
        "",
        "| Check | Status | Details |",
        "| --- | --- | --- |",
    ]
    for r in results:
        detail = r.summary
        if r.errors:
            detail = f"{len(r.errors)} error(s)" + (f" ({r.errors[0]})" if len(r.errors) == 1 else "")
        elif r.warnings and not detail:
            detail = f"{len(r.warnings)} warning(s)"
        lines.append(f"| {r.name} | **{icon[r.status]}** | {detail} |")
    lines.append("")
    report = "\n".join(lines)
    print("\n" + report, flush=True)
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as fh:
            fh.write(report)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run yasa-uast-migration repository checks.")
    parser.add_argument("--repo-root", type=pathlib.Path, default=pathlib.Path("."))
    parser.add_argument("--event", default=os.environ.get("GITHUB_EVENT_NAME", "local"))
    parser.add_argument("--base", default=None, help="Base commit SHA for incremental diff checks.")
    parser.add_argument("--head", default="HEAD", help="Head commit SHA/ref.")
    parser.add_argument("--check-all-submodules", action="store_true")
    parser.add_argument("--skip-submodules", action="store_true")
    parser.add_argument("--check-all-sha256", action="store_true")
    args = parser.parse_args(argv)

    repo_root = args.repo_root.resolve()
    tree = read_tree(repo_root, args.head)
    tracked, gitlinks = tree
    submodule_paths = set(gitlinks)
    full = args.event == "workflow_dispatch"
    if args.event == "push":
        full = not args.base or set(args.base) == {"0"} or run_git(
            repo_root, ["rev-parse", "--verify", "--quiet", "--end-of-options", f"{args.base}^{{commit}}"],
            check=False,
        ).returncode != 0
    touched = sorted(tracked) if full else get_changed_files(repo_root, args.base, args.head)
    changed_files = [path for path in touched if path in tracked]
    token = os.environ.get("GITHUB_TOKEN")

    results: list[CheckResult] = []
    results.append(check_public_boundary(repo_root, ref=args.head))

    if args.skip_submodules:
        results.append(CheckResult(name="Submodule pointers", status="SKIP", summary="Skipped by flag"))
    else:
        check_all_subs = args.check_all_submodules or args.event in ("push", "workflow_dispatch")
        results.append(
            check_submodules(
                repo_root,
                changed_files=touched,
                tree=tree,
                check_all=check_all_subs,
                ref=args.head,
                token=token,
            )
        )

    results.append(check_sanitization_and_json(repo_root, changed_files, submodule_paths))
    results.append(check_markdown_links(repo_root, changed_files, submodule_paths))
    results.append(check_sha256sums(repo_root, touched, check_all=full or args.check_all_sha256, tracked=tracked))
    results.append(check_large_files(repo_root, changed_files, submodule_paths))

    scope = "Full (all tracked paths)" if full else "Incremental (changed paths)"
    write_step_summary(results, args.event, scope, len(touched))
    return 1 if any(r.status == "FAIL" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
