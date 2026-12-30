#!/usr/bin/env bash
# Unpacked, verified meshoptimizer v0.22 source in $D/mesh.
set -eu
cd "$D"
echo 'e296cf0685b6421f84bd8a44d0a3cca82a219500f11c793dfbb6087ec86bb1a3  mesh.tar.gz' | sha256sum -c -
cmake -S mesh -B mesh-build -G Ninja -DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
  -DCMAKE_EXPORT_COMPILE_COMMANDS=ON -DCMAKE_BUILD_TYPE=Release -DMESHOPT_BUILD_DEMO=OFF \
  -DMESHOPT_BUILD_GLTFPACK=OFF -DMESHOPT_BUILD_SHARED_LIBS=OFF
cmake --build mesh-build --target meshoptimizer -j 3
ninja -C mesh-build -t compdb-targets meshoptimizer >mesh-build/target.json
cp mesh-build/compile_commands.json mesh-build/compile_commands.all.json
