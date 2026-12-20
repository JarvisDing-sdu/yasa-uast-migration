#!/usr/bin/env bash
set -euo pipefail
r=$1
scope=$2
workers=${DUMP_WORKERS:-3}
[[ $workers =~ ^[1-3]$ ]]
shift 2
[[ $r =~ ^[a-zA-Z0-9_-]+$ && $# -gt 0 && -f "$scope" ]]
here=$(cd "$(dirname "$0")" && pwd)
prev="$here/../../validation-20261219-perf/replay"
cd "$ROOT/engine"
mkdir "$D/$r"
sha256sum src/engine/parser/c-family/clang-uast.ts src/engine/analyzer/c-family/c/{c-analyzer,c-const-eval}.ts \
    src/interface/compiler-dump.ts src/util/deep-json.ts \
    src/engine/parser/c-family/{compiler-declarations,compiler-export-options,indexed-reference,native-extractor}.ts \
    src/engine/analyzer/c-family/{c-family-analyzer,cpp/cpp-analyzer}.ts \
    native/clang-extractor/build/yasa-clang-extractor > "$D/$r/mapper.sha"
sha256sum "$scope" > "$D/$r/inputs.sha"
for p in "$@"; do
  [[ $p =~ ^[a-z0-9]+$ ]]
  d="$D/$r/$p"
  db="$D/$p-build/compile_commands.json"
  sha256sum "$db" > "$d.db.sha"
  [[ $(df -Pk "$D" | awk 'END{print $4}') -gt 3297280 ]] || exit 9
  [[ $(df -Pk "$ROOT" | awk 'END{print $4}') -gt 2097152 ]] || exit 9
  echo "start $r/$p"
  selection=$(python3 -B - "$here" "$p" "$scope" <<'PY'
from pathlib import Path
import json, os, sys
sys.path.insert(0,sys.argv[1])
from freeze import inputs, D, digest
p=sys.argv[2]
expected=json.loads(Path(sys.argv[3]).read_bytes())
assert inputs(p)==expected['projects'][p] and digest(Path(sys.argv[1])/'expect.md')==expected['witness']
sources=[D/x for x in expected['projects'][p]['files']]
common=Path(os.path.commonpath([D/p,*sources]))
assert sources and common.is_relative_to(D)
print(common)
PY
)
  /usr/bin/time -f '%e' -o "$d.time" python3 -B "$prev/stream.py" dump "$d" \
    node --import tsx src/main.ts --language c-cpp --sourcePath "$selection" \
    --compileCommands "$db" --dumpAllAST --report "$d" --workerCount "$workers" > "$d.log" 2>&1 || { tail -c 680 "$d.log"; exit 1; }
  code=0
  python3 -B "$prev/stream.py" check "$d/manifest.json" \
    --expected "$(python3 -c 'import sys,json; print(len(json.load(open(sys.argv[1]))))' "$db")" \
    --strict > "$d.out" || code=$?
  echo "$code" > "$d.strict.code"
  echo "$p strict exit $code"
  [[ $code = 0 || $code = 3 ]] || exit "$code"
  if [[ ${WIDE_DUMPS:-0} = 1 ]]; then
    python3 -B "$here/large.py" hash "$r" "$p"
  else
    node "$prev/fingerprint.cjs" "$r" "$p"
  fi
  sha256sum --quiet -c "$D/$r/mapper.sha"
done
