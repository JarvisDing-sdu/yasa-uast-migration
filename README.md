# YASA UAST Migration Workspace

**语言接入研究**　[阅读指南、Agent Skill、C/C++ 样例与五项目回归记录](workstreams/uast-adaptation/)

**C/C++ 项目入口：** [Engine 源码](engine/) · [UAST 与解析器](uast/) · [C/C++ 阶段报告](workstreams/c-family/C与CPP解析器调研与实施规划.md)。看调用图结果，可直接打开 [11 月 27 日性能对照](workstreams/c-family/yasa-c-extension/callgraph-eval/results/mac-single-worker-comparison-2026-11-27.json) 或 [12 月 6 日批量评测及失败说明](workstreams/c-family/yasa-c-extension/callgraph-eval/reports/05-c-family-route-b-batch-20261206.md)。

This workspace isolates the Python UAST migration from the Code Scanner application and
the follow-on DL cross-language research work.

`engine/` and `uast/` are Git submodules pinned to commits in the separately
maintained `JarvisDing-sdu/yasa-engine` and `JarvisDing-sdu/yasa-uast`
repositories. Each repository has its own `main` branch and history.

## Repository structure

```text
JarvisDing-sdu/yasa-uast-migration     public integration workspace
├── engine/ -> JarvisDing-sdu/yasa-engine (submodule)
└── uast/   -> JarvisDing-sdu/yasa-uast   (submodule)

JarvisDing-sdu/yasa-dl-cross-language private independent research repository
```

The integration repository pins exact component commits. Updating a component
therefore requires two commits: first push the component repository, then update
the corresponding submodule pointer here. The former special component branches
in this repository are retained only as recoverable history and are no longer
the active submodule remotes.

## Local Setup

Copy `config/local-tools.env.example` to `config/local-tools.env` and adjust paths if necessary. The local file is ignored and must not be committed.

## Layout

- `engine/`: YASA-Engine source and Engine-side integration tests.
- `uast/`: YASA-UAST source; Go/Python/C parser implementation belongs here.
- `workstreams/yasa-python-migration/`: parser migration documents, baseline scripts and reports.
- [C/C++ workstream](workstreams/c-family/C与CPP解析器调研与实施规划.md): shared parser reports, C and C++ regression tools, and real-project benchmarks.
Private DL cross-language research remains physically available under the local
`workstreams/dl-cross-language-research/` directory, but is deliberately Git-ignored by this
public repository and managed by its own private repository.

See [workstreams/README.md](workstreams/README.md) for the public ownership boundary.

## Public repository boundary

Private workstream files and `.env` credentials must never be added to this
repository, including with `git add -f`. Enable the local commit/push guard after
cloning:

```bash
git config core.hooksPath .githooks
```

The guard checks the index and proposed pushed tree. It does not erase files
from old commits, and local hooks do not replace a review of staged changes.

Pull requests and pushes to `main` also run automated [Repository Checks](.github/workflows/repo-checks.yml) (public boundary guard, submodule pointer reachability, incremental path/JSON/Markdown link checks, `SHA256SUMS` verification, and >10 MiB file warnings).

Incremental checks include checksum manifests in directories affected by deletions and moves.
PRs query only changed submodules unless `.gitmodules` changes. Pushes always check all submodules.
Manual runs and pushes without a usable base scan all tracked paths at `HEAD`, so existing broken links can fail the run.
