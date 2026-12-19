"""Save independent Clang AST evidence at the same compilation database setting."""
import json
import os
from pathlib import Path
import shlex
import subprocess

root = Path(os.environ["D"]).resolve()
cases = [
    ("bullet", "btMiniSDF.cpp", "btShapeGradients::operator()"),
    ("bullet", "btMiniSDF.cpp", "btVector3::operator float"),
    ("bullet", "btMiniSDF.cpp", "btMiniSDF::shape_function_"),
    ("zxing", "BitMatrix.cpp", "BitMatrix::get"),
    ("recast", "RecastRegion.cpp", "mergeAndFilterRegions"),
]


def check(project, source, symbol):
    db = root / (project + "-build/compile_commands.json")
    record, = (r for r in json.loads(db.read_text()) if r["file"].endswith("/" + source))
    args = record.get("arguments") or shlex.split(record["command"])
    if "-o" in args:
        i = args.index("-o")
        del args[i:i+2]
    args.remove("-c")
    args.extend(["-fsyntax-only", "-Xclang", "-ast-dump", "-Xclang", "-ast-dump-filter=" + symbol])
    out = subprocess.run(args, cwd=record["directory"], capture_output=True, check=True).stdout
    if not out.strip():
        raise ValueError(symbol)
    path = root / "facts" / (project + "-" + symbol.replace("::", "_").replace(" ", "-") + ".txt")
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(out)
    print(project, symbol, len(out))


if __name__ == "__main__":
    for case in cases:
        check(*case)
