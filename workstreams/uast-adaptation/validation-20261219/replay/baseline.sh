#!/usr/bin/env bash
# Run with ROOT pointing to the migration checkout. No git checkout or reset.
set -euo pipefail
mkdir "$D/base-engine"
cd "$ROOT/engine"
git archive c0a789db3c1063a0c91d8bc1862d4f0744ea36c3 src tsconfig.json package.json | tar -xf - -C "$D/base-engine"
for f in native node_modules resource deps; do
  ln -s "$ROOT/engine/$f" "$D/base-engine/$f"
done
