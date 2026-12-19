#!/usr/bin/env bash
# Use already verified Imath and libdeflate sources. Only install in the experiment directory.
set -euo pipefail
cd "${D:?set D first}"
cmake --install deflate-build --prefix "$D/exr-deps"
cmake -S imath -B imath-static -G Ninja -DBUILD_SHARED_LIBS=OFF -DBUILD_TESTING=OFF \
  -DCMAKE_BUILD_TYPE=Release -DIMATH_INSTALL=ON -DCMAKE_INSTALL_LIBDIR=lib \
  -DCMAKE_INSTALL_PREFIX="$D/exr-deps" -DFETCHCONTENT_FULLY_DISCONNECTED=ON
cmake --build imath-static --parallel "${BUILD_JOBS:-2}" --target Imath
cmake --install imath-static --prefix "$D/exr-deps"
