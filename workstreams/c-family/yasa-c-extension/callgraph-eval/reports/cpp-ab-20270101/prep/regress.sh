#!/bin/bash
. "$(dirname "$0")/common.sh"
root=$PWD
for proj in abseil jsoncpp; do
  test "$(find "raw/$proj" -name metrics.json | wc -l |tr -d ' ')" = 20
done
test ! -e raw/regression
mkdir -p raw/regression
run_suite() (
  cd "$root/$1/engine"
  dest="$root/raw/regression/$1-$2"
  mkdir -p "$dest/tmp"
  export TMPDIR="$dest/tmp" YASA_BENCH_RESULTS="$dest"
  export YASA_NATIVE_TEST_HELPER="$PWD/native/clang-extractor/build/yasa-clang-extractor"
  # Use the stock CLI and test code. Raw standard streams are preserved separately.
  status=0
  node --import tsx node_modules/mocha/bin/mocha --exit --reporter "$root/prep/reporter.cjs" "test/c-family/analyzer/test-$2.ts" >"$dest/stdout.log" 2>"$dest/stderr.log" || status=$?
  printf '%s\n' "$status" >"$dest/exit"
  echo "$1 $2 exit=$status"
)
run_fast() {
  for test_name in mixed-cli mixed-regressions cpp review-regressions; do
    run_suite "$1" "$test_name"
  done
}
for side in A B; do
    run_suite "$side" clang-engine &
    run_fast "$side" &
done
wait
python3.14 -B - <<'PY'
import json,pathlib
for path in sorted(pathlib.Path("raw/regression").glob("*-*")):
 p=path/'result.json'
 if not p.exists():print(path, 'no results');continue
 data=json.loads(p.read_text())
 print(path,data['stats'])
 for f in data['failures'][:3]:print('FAILED',f['title'],f['err']['message'][:120])
PY
