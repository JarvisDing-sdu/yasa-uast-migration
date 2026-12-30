"""Exercise real libraries on finite, deterministic inputs without scanning their code."""

import argparse
import concurrent.futures
import json
from pathlib import Path
import subprocess as sp
import tempfile
from astcheck import ROOT, save, sha, space
from projects import PROJECTS, PLAN, matches_database

API = ROOT / "real/expected.json"
GRID = [(x, k) for k in (0, 1) for x in range(4)]
DRIVER = """#include <stdio.h>
int observe(int, int, int[4]);
int main(void) {
    for (int pass=0;pass<3;pass++){
        for(int j=0;j<8;j++){
            int index = pass == 0 ? j : (pass==1 ? 7-j : (j+3)%8);
            int out[4]={-90,-91,-92,-93};
            int status=observe(index%4,index/4,out);
            if (status) return status;
            printf("%d %d %d %d %d %d\\n",pass,index,out[0],out[1],out[2],out[3]);
        }
    }
    return 0;
}
"""


def check_output(text, vectors):
    values = {}
    for line in text.splitlines():
        p, index, *data = map(int, line.split())
        if (
            p not in range(3)
            or index not in range(8)
            or len(data) != 4
            or (p, index) in values
        ):
            raise ValueError(f"Unexpected observation {line}")
        values[p, index] = data
    if len(values) != 24:
        raise ValueError("incomplete API observations")
    orders = [list(range(8)), list(range(7, -1, -1)), [3, 4, 5, 6, 7, 0, 1, 2]]
    if list(values) != [(p, i) for p, order in enumerate(orders) for i in order]:
        raise ValueError("unexpected API observation order")
    for p in range(3):
        observed = [[values[p, i][col] for i in range(8)] for col in range(4)]
        if observed != vectors:
            raise ValueError(
                f"pass {p} differs from independent oracle {observed} vs {vectors}"
            )
    return observed


def labels(vectors):
    if len(vectors) != 4 or any(
        len(v) != 8 or any(type(n) is not int for n in v) for v in vectors
    ):
        raise ValueError("four integer vectors of eight observations required")
    result = [
        "T" if len(set(v[:4])) > 1 or len(set(v[4:])) > 1 else "F" for v in vectors
    ]
    if any(sorted(result[i : i + 2]) != ["F", "T"] for i in (0, 2)):
        raise ValueError("expected a contrast in each pair")
    return result


def verify_one(key, info, build, cc, opt):
    cpp = PROJECTS[key]["language"] == "C++"
    ext = ".cpp" if cpp else ".c"
    case = ROOT / "real/api" / (key + ext)
    dirs = {"src": build / "src" / key, "build": build / "build" / key}
    flags = [
        "-std=c++20" if cpp else "-std=c11",
        opt,
        "-Wall",
        "-Wextra",
        "-Werror",
        "-pedantic",
        *info["options"],
    ]
    for dep in info["include"]:
        d, _, sub = dep.partition("/")
        flags.extend(["-isystem", str(dirs[d] / sub)])
    libs = []
    for link in info["link"]:
        if link.startswith("-l"):
            libs.append(link)
        else:
            archives = sorted(dirs["build"].glob(link))
            if not archives:
                raise FileNotFoundError(f"missing {key}/{link}")
            libs.extend(archives)
    with tempfile.TemporaryDirectory(prefix="family-api-") as tmp:
        work = Path(tmp)
        driver = work / ("driver" + ext)
        driver.write_text(DRIVER)
        exe = work / "run"
        command = [
            cc,
            *flags,
            case,
            driver,
            "-Wl,--start-group",
            *libs,
            "-Wl,--end-group",
            "-lm",
            "-pthread",
            "-o",
            exe,
        ]
        proc = sp.run(command, cwd=work, capture_output=True, text=True, timeout=150)
        if proc.returncode:
            raise RuntimeError(
                f"failed to compile {key} {cc} {opt}: {proc.stderr[:1800]}"
            )
        observations = check_output(
            sp.check_output([exe], cwd=work, text=True, timeout=30), info["vectors"]
        )
        return dict(
            compiler=cc,
            opt=opt,
            outputs=labels(observations),
            vectors_sha256=sha(json.dumps(observations).encode()),
        )


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("build", type=Path)
    a.add_argument("out", type=Path)
    a.add_argument("--summary", type=Path, required=True)
    a.add_argument(
        "--projects", choices=list(PROJECTS), nargs="+", default=list(PROJECTS)
    )
    a.add_argument("--jobs", type=int, default=3)
    args = a.parse_args()
    work = args.build.resolve()
    space(work)
    manifest = json.loads(API.read_text(encoding="utf8"))
    base = json.loads(args.summary.read_text(encoding="utf8"))
    if set(PROJECTS) != set(manifest) or base["plan_sha256"] != sha(PLAN.read_bytes()):
        raise ValueError("API roster or project manifest mismatch")
    report = dict(
        scope="numeric API outputs; wrappers use four builds against the same libraries",
        grid=GRID,
        orders=["forward", "reverse", "rotate"],
        plan_sha256=base["plan_sha256"],
        expected_sha256=sha(API.read_bytes()),
        driver_sha256=sha(DRIVER.encode()),
        library_compiler=base["environment"]["compiler"],
        compilers={},
        projects={},
    )
    for cc in ("clang", "clang++", "gcc", "g++"):
        report["compilers"][cc] = sp.check_output(
            [cc, "--version"], text=True
        ).splitlines()[0]
    jobs = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for key in args.projects:
            cpp = PROJECTS[key]["language"] == "C++"
            if not matches_database(key, work, base["projects"][key]):
                raise ValueError(
                    "build configuration does not belong to export: " + key
                )
            case = ROOT / "real/api" / (key + (".cpp" if cpp else ".c"))
            info = manifest[key]
            signatures = labels(info["vectors"])
            if len(info["scenes"]) != 2 or len(info["expressions"]) != 4:
                raise ValueError("bad oracle")
            report["projects"][key] = dict(
                file=case.relative_to(ROOT).as_posix(),
                sha256=sha(case.read_bytes()),
                labels=signatures,
                vectors=info["vectors"],
                runs=[],
            )
            for cc in ("clang++", "g++") if cpp else ("clang", "gcc"):
                for opt in ("-O0", "-O2"):
                    jobs[pool.submit(verify_one, key, info, work, cc, opt)] = key
        problems = []
        for job, key in jobs.items():
            try:
                report["projects"][key]["runs"].append(job.result())
            except Exception as exc:
                problems.append(f"{key}: {exc}")
        if problems:
            raise RuntimeError("\n".join(problems))
    save(args.out, report)
    print(
        f"{len(report['projects'])} real libraries, {len(jobs)} wrapper builds, {len(jobs) * 24} executions"
    )


if __name__ == "__main__":
    main()
