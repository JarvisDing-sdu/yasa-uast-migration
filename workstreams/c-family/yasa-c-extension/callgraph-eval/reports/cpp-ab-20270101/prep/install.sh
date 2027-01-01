#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
if ! test -e B/uast; then git clone -q --no-hardlinks --no-checkout A/uast B/uast; git -C B/uast -c advice.detachedHead=false checkout -q --detach 6f10528fa45e98312279163ffefbcd25cb128758; fi
for component in uast/parser-C uast/parser-CPP engine; do
  cd "$root/A/$component"
  echo "$component"
  npm ci --ignore-scripts --no-fund --no-audit --prefer-offline --fetch-retries=2 --replace-registry-host=always --registry=https://registry.npmjs.org/
  if test "$component" != engine; then npm run build; fi
  cd "$root/B/$component"
  npm ci --ignore-scripts --no-fund --no-audit --prefer-offline --fetch-retries=2 --replace-registry-host=always --registry=https://registry.npmjs.org/
  if test "$component" != engine; then npm run build; fi
done
