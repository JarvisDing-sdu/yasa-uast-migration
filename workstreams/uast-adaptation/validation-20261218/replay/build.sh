set -eu
cd "$(dirname "$0")"
LIST="$PWD/archives.sha256"
(cd "$ARCHIVES" && sha256sum -c "$LIST")
for p in leveldb box2d re2 libxml2 libgit2; do
  case "$p" in
    leveldb) flags="-DLEVELDB_BUILD_TESTS=OFF -DLEVELDB_BUILD_BENCHMARKS=OFF";;
    box2d) flags="-DBOX2D_BUILD_TESTBED=OFF -DBOX2D_BUILD_UNIT_TESTS=OFF";;
    re2) flags="-DRE2_BUILD_TESTING=OFF";;
    libxml2) flags="-DLIBXML2_WITH_PYTHON=OFF -DLIBXML2_WITH_TESTS=OFF -DLIBXML2_WITH_PROGRAMS=OFF";;
    libgit2) flags="-DBUILD_TESTS=OFF -DBUILD_CLI=OFF -DUSE_SSH=OFF";;
  esac
  mkdir -p "$p"
  tar --no-same-owner -xzf "$ARCHIVES/$p.tar.gz" --strip-components=1 -C "$p"
  cmake -S "$p" -B "$p-build" -G Ninja -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCMAKE_EXPORT_COMPILE_COMMANDS=ON -DCMAKE_BUILD_TYPE=Release $flags >"$p.configure" 2>&1 || { tail -16 "$p.configure"; exit 1; }
  echo "Configured $p"
done
for p in leveldb box2d re2 libxml2 libgit2; do
  cmake --build "$p-build" -j6 >"$p.build" 2>&1 && echo "Built $p" || { tail -12 "$p.build"; exit 1; }
done
