#!/usr/bin/env bash
# Build the exact target, then select its C and C++ compilation entries.
set -euo pipefail
cd "$D"
mode=$1; shift
[[ $mode = configure || $mode = build || $mode = all ]] && [[ $# -ge 1 ]] || exit 2
for p in "$@"; do
  src=$p
  b=$p-build
  case $p in
    yaml) target=yaml-cpp; flags=(-DYAML_CPP_BUILD_TESTS=OFF -DYAML_CPP_BUILD_TOOLS=OFF -DYAML_CPP_BUILD_CONTRIB=OFF "-DCMAKE_CXX_FLAGS=-include cstdint");;
    abseil) target=flags_parse; flags=(-DABSL_BUILD_TESTING=OFF -DCMAKE_CXX_STANDARD=17);;
    draco) target=draco_static; flags=(-DDRACO_TESTS=OFF);;
    zstd) target=libzstd_static; src=$p/build/cmake; flags=(-DZSTD_BUILD_TESTS=OFF -DZSTD_BUILD_PROGRAMS=OFF -DZSTD_BUILD_SHARED=OFF);;
    libzip) target=zip; flags=(-DBUILD_TOOLS=OFF -DBUILD_REGRESS=OFF -DBUILD_EXAMPLES=OFF -DBUILD_OSSFUZZ=OFF -DBUILD_DOC=OFF);;
    brotli) target=brotli; flags=();;
    libzmq) target=libzmq-static; flags=(-DBUILD_TESTS=OFF -DBUILD_SHARED=OFF -DBUILD_STATIC=ON -DWITH_DOCS=OFF -DWITH_PERF_TOOL=OFF);;
    ebml) target=ebml; flags=();;
    glslang) target=glslang; flags=(-DBUILD_EXTERNAL=OFF -DGLSLANG_TESTS=OFF -DENABLE_OPT=OFF -DENABLE_GLSLANG_BINARIES=OFF -DENABLE_PCH=OFF);;
    imath) target=Imath; flags=(-DBUILD_TESTING=OFF -DIMATH_INSTALL=OFF);;
    capnp) target=kj-async; src=$p/c++; flags=(-DBUILD_TESTING=OFF -DWITH_OPENSSL=OFF);;
    zng) target=zlib; flags=(-DZLIB_ENABLE_TESTS=OFF -DZLIBNG_ENABLE_TESTS=OFF -DWITH_GTEST=OFF);;
    geos) target=geos; flags=(-DBUILD_TESTING=OFF -DBUILD_BENCHMARKS=OFF);;
    deflate) target=libdeflate_static; flags=(-DLIBDEFLATE_BUILD_SHARED_LIB=OFF -DLIBDEFLATE_BUILD_GZIP=OFF
      -DLIBDEFLATE_BUILD_TESTS=OFF "-DCMAKE_INSTALL_PREFIX=$D/exr-deps" -DCMAKE_INSTALL_LIBDIR=lib);;
    qhull) target=user_eg3; flags=(-DBUILD_STATIC_LIBS=ON -DBUILD_TESTING=OFF);;
    flac) target=FLAC++; flags=(-DBUILD_CXXLIBS=ON -DBUILD_PROGRAMS=OFF -DBUILD_EXAMPLES=OFF
      -DBUILD_TESTING=OFF -DBUILD_DOCS=OFF -DINSTALL_MANPAGES=OFF -DWITH_OGG=OFF);;
    glog) target=glog; flags=(-DWITH_GFLAGS=OFF -DWITH_GTEST=OFF -DBUILD_TESTING=OFF);;
    pugixml) target=pugixml-static; flags=(-DPUGIXML_BUILD_TESTS=OFF);;
    opensubdiv) target=osd_static_cpu; flags=()
      for feature in EXAMPLES TUTORIALS REGRESSION PTEX DOC OMP TBB CUDA OPENCL CLEW OPENGL METAL DX TESTS GLTESTS GLEW GLFW; do
        flags+=("-DNO_$feature=ON")
      done;;
    leptonica) target=leptonica; flags=(-DBUILD_PROG=OFF -DSW_BUILD=OFF -DBUILD_TESTING=OFF);;
    exr) target=OpenEXR; flags=(-DBUILD_TESTING=OFF -DOPENEXR_BUILD_TOOLS=OFF -DOPENEXR_BUILD_EXAMPLES=OFF
      -DOPENEXR_INSTALL=OFF "-DCMAKE_PREFIX_PATH=$D/exr-deps");;
    *) exit 2;;
  esac
  if [[ $mode != build ]]; then
    cmake -S "$src" -B "$b" -G Ninja -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DBUILD_SHARED_LIBS=OFF -DFETCHCONTENT_FULLY_DISCONNECTED=ON \
      -DCMAKE_EXPORT_COMPILE_COMMANDS=ON -DCMAKE_BUILD_TYPE=Release "${flags[@]}" >"$p.configure" 2>&1 || { tail -18 "$p.configure"; exit 1; }
    ninja -C "$b" -t compdb-targets "$target" >"$b/target.json"
    echo "configured $p $target"
  fi
  if [[ $mode = configure ]]; then continue; fi
  cmake --build "$b" --target "$target" -j "${BUILD_JOBS:-4}" > "$p.build" 2>&1 || { tail -14 "$p.build"; exit 1; }
  ninja -C "$b" -t compdb-targets "$target" >"$b/target.json"
  python3 - "$b" "$target" <<'PY'
from pathlib import Path
import json, sys
b = Path(sys.argv[1])
db = b / 'compile_commands.json'
whole = b / 'compile_commands.all.json'
if not whole.exists():
    db.replace(whole)
records = json.loads(whole.read_text())
targets = json.loads((b/'target.json').read_text())
def output(record):
    return (Path(record['directory']) / record['output']).resolve()
objects = {output(r) for r in targets if r.get('output','').endswith('.o')}
built = [r for r in records if output(r) in objects]
assert objects and {output(r) for r in built} == objects and len(built)==len(objects)
assert all(f.is_file() for f in objects)
selected = [r for r in built if Path(r['file']).suffix in {'.c','.cc','.cpp','.cxx','.C','.cp','.c++','.CPP'}]
excluded = [r['file'] for r in built if r not in selected]
assert all(Path(x).suffix in ('.s','.S') for x in excluded)
db.write_text(json.dumps(selected, indent=2))
print(b, sys.argv[2], len(selected), len({r['file'] for r in selected}), 'from', len(records), 'excluding', excluded)
PY
done
