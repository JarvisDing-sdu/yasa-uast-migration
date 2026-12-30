#!/usr/bin/env bash
# Run from the YASA workspace root. Optionally set CXX to an absolute clang++ path.
set -eu
demo=$(cd "$(dirname "$0")" && pwd)
check=$(dirname "$demo")/yasa-uast-adapter/scripts/check_dump.py
out=$(mktemp -d)
echo "Reports: $out"
compiler="${CXX:-$(command -v clang++)}"
db="$out/compile_commands.json"
python3 - "$demo/src" "$db" "$compiler" <<'PY'
import json,sys
from pathlib import Path
root,db,cxx=sys.argv[1:]
rows=[dict(directory=root,file=str(f),arguments=[cxx,"-std=c++17","-c",str(f)]) for f in sorted(Path(root).glob("*.cpp"))]
with open(db,"x",encoding="utf-8") as stream:
    json.dump(rows,stream,indent=2)
PY
cd engine
for unit in "$demo"/src/*.cpp; do
    name=$(basename "$unit" .cpp)
    node --import tsx src/main.ts --language c-cpp --dumpAST --sourcePath "$unit" --compileCommands "$db" --report "$out/$name.json"
done
node --import tsx src/main.ts --language c-cpp --dumpAllAST --sourcePath "$demo/src" --compileCommands "$db" --report "$out/batch"
python3 "$check" "$out/batch/manifest.json" --expected 4
python3 "$demo/assertions.py" "$out"
