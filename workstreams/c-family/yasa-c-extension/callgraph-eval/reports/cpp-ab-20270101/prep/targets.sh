#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
export LLVM_PREFIX=/opt/homebrew/opt/llvm SDKROOT="$(xcrun --show-sdk-path)"
export PATH="$LLVM_PREFIX/bin:$PATH"
export CC="$LLVM_PREFIX/bin/clang" CXX="$LLVM_PREFIX/bin/clang++"
if ! test -d src/jsoncpp/.git; then git -c advice.detachedHead=false clone --quiet --depth=1 --branch 1.9.6 https://github.com/open-source-parsers/jsoncpp.git src/jsoncpp; fi
build_tgt() {
  name=$1; target=$2; shift 2
  cmake -S "src/$name" -B "src/build-$name" -DCMAKE_EXPORT_COMPILE_COMMANDS=ON -DCMAKE_OSX_SYSROOT="$SDKROOT" -DCMAKE_CXX_STANDARD=17 -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DBUILD_SHARED_LIBS=OFF "$@"
  cmake --build "src/build-$name" --target "$target" --parallel 3
}
build_tgt jsoncpp jsoncpp_static -DJSONCPP_WITH_TESTS=OFF -DJSONCPP_WITH_POST_BUILD_UNITTEST=OFF -DBUILD_OBJECT_LIBS=OFF
build_tgt abseil strings -DABSL_BUILD_TESTING=OFF -DABSL_PROPAGATE_CXX_STD=ON
