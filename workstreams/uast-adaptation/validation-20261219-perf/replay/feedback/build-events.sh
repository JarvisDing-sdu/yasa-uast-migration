#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
llvm=${LLVM_ROOT:-"$ROOT/runtime/llvm-23.1.8"}
headers=${LLVM_HEADERS:-"$ROOT/artifacts/c-family-flow-1215-bXN4q6Qx/llvm23/usr/lib/llvm-23/include"}
name=${1:-events}
[[ $name = events || $name = methods || $name = details || $name = bindings || $name = calls || $name = symbols || $name = atomics || $name = resolved || $name = selected || $name = locals || $name = fields || $name = layouts ]]
source=$name
flags=()
if [[ $name = fields ]]; then source=locals; flags+=(-DWITH_FIELDS); fi
if [[ $name = layouts ]]; then source=locals; flags+=(-DWITH_LAYOUTS); fi
if [[ $name = details ]]; then source=methods; flags+=(-DMETHODS_DETAIL); fi
if [[ $name = bindings ]]; then source=methods; flags+=(-DMETHODS_DETAIL -DMETHODS_BINDINGS); fi
if [[ $name = calls ]]; then source=methods; flags+=(-DMETHODS_DETAIL -DMETHODS_BINDINGS -DMETHODS_CALLS); fi
if [[ $name = symbols || $name = resolved || $name = selected ]]; then source=methods; flags+=(-DMETHODS_DETAIL -DMETHODS_BINDINGS -DMETHODS_CALLS -DMETHODS_SYMBOLS); fi
if [[ $name = resolved || $name = selected ]]; then flags+=(-DMETHODS_EXPRESSION_RANGE); fi
if [[ $name = selected ]]; then flags+=(-DMETHODS_SELECTED); fi
if [[ $name = atomics ]]; then source=events; flags+=(-DWITH_ATOMICS); fi
"$CXX" -O1 -fPIC -shared -DNDEBUG -std=c++17 "${flags[@]}" -isystem "$headers" "$here/clang-$source.cpp" -o "$D/clang-$name.so" \
  -Wl,-rpath,"$llvm/lib" "$llvm/lib"/{libclang-cpp.so.23.1,libLLVM.so.23.1}
sha256sum "$here/clang-$source.cpp" "$D/clang-$name.so"
