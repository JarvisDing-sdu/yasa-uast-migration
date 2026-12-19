#!/usr/bin/env bash
set -eu
base=$(dirname "$(realpath "$0")")
cd "${D:?Set D to an empty temporary directory}"
while read -r project repo tag digest; do
  file="$project.tar.gz"
  [[ -s "$file" ]] || curl --retry 2 -fsSL --max-time 180 "https://codeload.github.com/$repo/tar.gz/refs/tags/$tag" -o "$file"
  echo "$digest  $file" | sha256sum --check
  mkdir "$project"
  tar --no-same-owner -xzf "$file" --strip-components=1 -C "$project"
done < "${1:-$base/sources.txt}"
