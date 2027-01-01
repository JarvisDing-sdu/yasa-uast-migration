#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
export LLVM_PREFIX=/opt/homebrew/opt/llvm SDKROOT="$(xcrun --show-sdk-path)" BUILD_JOBS=2
build_native(){
  cd "$root/$1/engine"
  sh native/clang-extractor/build.sh
  ctest --test-dir native/clang-extractor/build --output-on-failure
}
build_native A >logs/build-A.log 2>&1 & pa=$!
build_native B >logs/build-B.log 2>&1 & pb=$!
rc=0
wait "$pa" || rc=1
wait "$pb" || rc=1
tail -5 logs/build-A.log
tail -5 logs/build-B.log
exit "$rc"
