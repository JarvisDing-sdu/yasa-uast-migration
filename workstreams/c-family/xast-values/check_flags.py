"""Retest only the rejected C++ build on a private copy, retaining both flags."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess as sp
import tempfile

import projects
from astcheck import ROOT, ENGINE, BINARY, save, sha, snapshot
from compare_exports import snapshot as fingerprints, units, compare
from replay import duplicate

PATCH = ROOT / "experiments/heldout-flags.patch"
PLAN = ROOT / "real/heldout.json"
KEY = "onetbb"
FLAGS = ["-fstack-clash-protection", "-fcf-protection=full"]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("build", type=Path)
    ap.add_argument("reference", type=Path)
    ap.add_argument("out", type=Path)
    a = ap.parse_args()
    projects.PLAN = PLAN
    projects.PROJECTS = json.loads(PLAN.read_bytes())
    ref = json.loads((a.reference / "summary.json").read_bytes())
    cfg = ref["projects"][KEY]
    work = a.build.resolve()
    rows = projects.select_target(KEY, work)
    if (
        ref["plan_sha256"] != sha(PLAN.read_bytes())
        or ref["environment"]["engine"]["source_sha256"]
        != snapshot(ENGINE)["source_sha256"]
        or ref["environment"]["extractor_sha256"] != sha(BINARY.read_bytes())
        or projects.normalized(rows, work) != cfg["database_sha256"]
    ):
        raise ValueError("Use unmodified inputs, compiler database and Engine")
    a.out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="values-flags-") as tmp:
        dest = Path(tmp) / "engine"
        duplicate(dest, False)
        binary = dest / BINARY.relative_to(ENGINE)
        binary.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(BINARY, binary)
        before = fingerprints(dest)
        sp.run(
            ["patch", "--batch", "--fuzz=0", "-p1", "-i", PATCH],
            cwd=dest,
            check=True,
            timeout=30,
        )
        sp.run(
            [
                "node",
                "node_modules/typescript/bin/tsc",
                "-p",
                "tsconfig.json",
                "--noEmit",
            ],
            cwd=dest,
            check=True,
            timeout=240,
        )
        # Exercise the same argument gate. Accept the two exact spellings only.
        script = """import assert from 'node:assert/strict'
import {createRequire} from 'node:module'
const {safeArguments}=createRequire(import.meta.url)('./src/engine/parser/c-family/compiler-export-options.ts')
const v=JSON.parse(process.argv[1])
assert.deepEqual(safeArguments(v.slice()),v)
for (const s of v) assert.throws(()=>safeArguments([s+'extra']))"""
        sp.run(
            [
                "node",
                "--import",
                "tsx",
                "--input-type=module",
                "-e",
                script,
                json.dumps(FLAGS),
            ],
            cwd=dest,
            check=True,
            timeout=30,
        )
        result = projects.measure(
            KEY, work, a.out, ref["batch"], ref["workers"], engine=dest
        )
        changes = compare(
            units(a.reference / (KEY + ".csv")), units(a.out / (KEY + ".csv"))
        )
        save(
            a.out / "comparison.json",
            dict(
                project=KEY,
                database_sha256=cfg["database_sha256"],
                patch_sha256=sha(PATCH.read_bytes()),
                before=before,
                after=fingerprints(dest),
                flags=FLAGS,
                comparison=changes,
                export=result,
            ),
        )
        print(changes, flush=True)


if __name__ == "__main__":
    main()
