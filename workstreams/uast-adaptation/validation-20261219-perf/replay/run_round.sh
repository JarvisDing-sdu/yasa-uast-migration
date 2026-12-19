#!/usr/bin/env bash
# Single-project batches bound temporary usage, including on quota-limited tmpfs.
set -euo pipefail
r=$1
shift
[[ $r =~ ^[a-zA-Z0-9_-]+$ && $# -gt 0 ]]
here=$(cd "$(dirname "$0")" && pwd)
prev="$here/../../validation-20261219/replay"
workspace=$(cd "$here/../../.." && pwd)
cd "$ROOT/engine"
mkdir "$D/$r"
sha256sum src/engine/parser/c-family/clang-uast.ts src/engine/analyzer/c-family/c/c-analyzer.ts > "$D/$r/mapper.sha"
for p in "$@"; do
  [[ $p =~ ^[a-z0-9]+$ ]]
  d="$D/$r/$p"
  db="$D/$p-build/compile_commands.json"
  sha256sum "$db" > "$d.db.sha"
  reserve=4194304
  if [[ ${STREAM_DUMPS:-0} == 1 ]]; then reserve=3399680; fi
  [[ $(df -Pk "$D" | awk 'END{print $4}') -gt $reserve ]] || exit 9
  [[ $(df -Pk "$workspace" | awk 'END{print $4}') -gt 2097152 ]] || exit 9
  echo "start $r/$p"
  # The database is authoritative. A generated source may reside in the build tree.
  selection=$(python3 - "$D/$p" "$db" <<'PY'
from pathlib import Path
import json, os, sys
root, db = map(Path,sys.argv[1:])
rows = json.loads(db.read_bytes())
sources = [(Path(r["directory"])/r["file"]).resolve(strict=True) for r in rows]
common = Path(os.path.commonpath([root.resolve(),*sources]))
if not sources or not common.is_relative_to(root.resolve().parent):
    raise ValueError("the selected database must stay under the project workspace")
print(common)
PY
)
  runner=()
  checker=("$here/../../yasa-uast-adapter/scripts/check_dump.py")
  if [[ ${STREAM_DUMPS:-0} == 1 ]]; then
    runner=(python3 -B "$here/stream.py" dump "$d")
    checker=("$here/stream.py" check)
  fi
  /usr/bin/time -f '%e' -o "$d.time" "${runner[@]}" node --import tsx src/main.ts --language c-cpp --sourcePath "$selection" \
    --compileCommands "$db" --dumpAllAST --report "$d" --workerCount 4 > "$d.log" 2>&1 || { tail -c 680 "$d.log"; exit 1; }
  code=0
  python3 -B "${checker[@]}" "$d/manifest.json" \
    --expected "$(python3 -c 'import sys,json; print(len(json.load(open(sys.argv[1]))))' "$db")" \
    --strict > "$d.out" || code=$?
  echo "$code" > "$d.strict.code"
  [[ $code = 0 || $code = 3 ]] || exit "$code"
  echo "$p strict exit $code"
  node "$here/fingerprint.cjs" "$r" "$p"
  case "$p" in
    haru|xlsx|recast|zxing|geographic|taglib|bullet)
      if [[ ${STREAM_DUMPS:-0} == 1 ]]; then
        python3 -B "$here/stream.py" previous "$r" "$p"
      else
        python3 -B "$prev/verify.py" "$r" "$p"
      fi ;;
    *)
      python3 -B "$here/check_projects.py" "$r" "$p" ;;
  esac
  python3 -B "$here/pack.py" "$r" "$p"
  sha256sum -c "$D/$r/mapper.sha"
done
