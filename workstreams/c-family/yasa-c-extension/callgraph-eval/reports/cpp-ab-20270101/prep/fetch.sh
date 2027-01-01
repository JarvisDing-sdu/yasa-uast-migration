#!/bin/bash
# Reconstruct only the clean sources and fixture set used here.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p logs raw src inputs A B
export GIT_TERMINAL_PROMPT=0
fetch_version() {
  test ! -e "$1"
  git init -q "$1"
  git -C "$1" fetch -q --no-tags --depth=1 "https://github.com/$2.git" "$3"
  git -C "$1" -c advice.detachedHead=false checkout -q --detach FETCH_HEAD
  test "$(git -C "$1" rev-parse HEAD)" = "$3"
}
fetch_version A/engine JarvisDing-sdu/yasa-engine b29dc6f97368076c1b846d3986821f96522b8694
fetch_version B/engine JarvisDing-sdu/yasa-engine eceaf8f5253025efe365b8ae513134b5996657bb
fetch_version A/uast JarvisDing-sdu/yasa-uast 6f10528fa45e98312279163ffefbcd25cb128758
fetch_version src/abseil abseil/abseil-cpp d7aaad83b488fd62bd51c81ecf16cd938532cc0a
fetch_version src/jsoncpp open-source-parsers/jsoncpp 89e2973c754a9c02a49974d839779b151e95afd6
main=673acd86cccfd1d401104cfc5c5fb24bcd6e0e90
gold=workstreams/c-family/yasa-cpp-extension/fixtures/mixed
git init -q src/workspace
git -C src/workspace remote add origin https://github.com/JarvisDing-sdu/yasa-uast-migration.git
git -C src/workspace config remote.origin.promisor true
git -C src/workspace config remote.origin.partialclonefilter blob:none
git -C src/workspace fetch --no-tags --depth=1 --filter=blob:none origin "$main"
git -C src/workspace checkout "$main" -- "$gold"
for side in A B; do
  git -C src/workspace archive "$main" "$gold" | tar -xf - -C "$side"
  echo "ae7a9b326068054040a678e524f6009b2e10daf225377d70d51004fd55183e3d  $side/$gold/gold.json" | shasum -a 256 -c -
done
