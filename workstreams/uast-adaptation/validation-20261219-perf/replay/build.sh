#!/usr/bin/env bash
# Use the CMake command for each object actually needed by the named Ninja target.
set -euo pipefail
cd "${D:?set D to the extracted sources}"
for p in "$@"; do
 flags=()
 case $p in
   webp) target=webp; flags=(-DWEBP_BUILD_VWEBP=OFF -DWEBP_BUILD_EXTRAS=OFF);;
   spatial) target=spatialindex_c; flags=(-DBUILD_TESTING=OFF);;
   flatbuffers) target=flatc; flags=(-DFLATBUFFERS_BUILD_TESTS=OFF -DFLATBUFFERS_LIBCXX_WITH_CLANG=OFF);;
   poco) target=Foundation
     while read -r var; do
       [[ "$var" = ENABLE_FOUNDATION ]] || flags+=("-D$var=OFF")
     done < <(grep -Eio 'option\(ENABLE_[A-Za-z0-9_]+' poco/CMakeLists.txt |cut -d'(' -f2 |sort -u);;
   opus) target=opus; flags=(-DOPUS_BUILD_TESTING=OFF -DOPUS_BUILD_PROGRAMS=OFF);;
   benchmark) target=benchmark; flags=(-DBENCHMARK_ENABLE_TESTING=OFF -DBENCHMARK_ENABLE_WERROR=OFF -DHAVE_CXX_FLAG_PEDANTIC_ERRORS=OFF);;
   *) echo "unknown project $p"; exit 2;;
 esac
 b=$p-build
 cmake -S "$p" -B "$b" -G Ninja -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DBUILD_SHARED_LIBS=OFF \
   -DCMAKE_EXPORT_COMPILE_COMMANDS=ON -DCMAKE_BUILD_TYPE=Release "${flags[@]}" >"$p.configure" 2>&1 || { tail -18 "$p.configure"; exit 1; }
 cmake --build "$b" --target "$target" -j 5 > "$p.build" 2>&1 || { tail -14 "$p.build"; exit 1; }
 ninja -C "$b" -t compdb-targets "$target" >"$b/target.json"
 python3 - "$b" "$target" <<'PY'
from pathlib import Path
import json, sys
b = Path(sys.argv[1])
db = b / 'compile_commands.json'
db.replace(b/'compile_commands.all.json')
records = json.loads((b/'compile_commands.all.json').read_text())
targets = json.loads((b/'target.json').read_text())
def output(record):
    return (Path(record['directory']) / record['output']).resolve()
objects = {output(r) for r in targets if r.get('output','').endswith('.o')}
selected = [r for r in records if output(r) in objects]
assert objects and {output(r) for r in selected} == objects and len(selected)==len(objects)
assert all(f.is_file() for f in objects)
db.write_text(json.dumps(selected, indent=2))
print(b, sys.argv[2],len(selected),len({r['file'] for r in selected}), 'from', len(records))
PY
done
