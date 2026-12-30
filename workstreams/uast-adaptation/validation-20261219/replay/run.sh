#!/usr/bin/env bash
set -eu
r=$1; shift
if [[ "$r" = before ]]; then cd "$D/base-engine"; else cd "$ROOT/engine"; fi
mkdir "$D/$r"
sha256sum src/engine/parser/c-family/clang-uast.ts src/engine/analyzer/c-family/c/c-analyzer.ts > "$D/$r/mapper.sha"
for p in "$@"; do
  d="$D/$r/$p"
  db="$D/$p-build/compile_commands.json"
  sha256sum "$db" > "$d.db.sha"
  [[ $(df -Pk "$D" | awk 'END{print $4}') -gt 3500000 ]] || exit 9
  [[ $(df -Pk "$ROOT" | awk 'END{print $4}') -gt 2000000 ]] || exit 9
  echo "start $r/$p"
  /usr/bin/time -f '%e' -o "$d.time" node --import tsx src/main.ts --language c-cpp --sourcePath "$D/$p" --compileCommands "$db" --dumpAllAST --report "$d" --workerCount 4 > "$d.log" 2>&1 || { tail -c 600 "$d.log"; exit 1; }
  [[ -f "$d/manifest.json" ]] || exit 1
  code=0
  python3 "$ROOT/workstreams/uast-adaptation/yasa-uast-adapter/scripts/check_dump.py" "$d/manifest.json" --expected "$(python3 -c 'import sys,json; print(len(json.load(open(sys.argv[1]))))' "$db")" --strict > "$d.out" || code=$?
  echo "$code" > "$d.strict.code"
  [[ $code = 0 || $code = 3 ]] || exit "$code"
  echo "$p strict exit $code"
  du -sh "$d"
done
sha256sum -c "$D/$r/mapper.sha"
