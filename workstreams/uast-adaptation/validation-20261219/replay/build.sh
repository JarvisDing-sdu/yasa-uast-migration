#!/usr/bin/env bash
set -eu
cd "${D:?set D to the source directory}"
for p in recast zxing geographic haru xlsx taglib bullet; do
  case $p in
    recast) flags="-DRECASTNAVIGATION_DEMO=OFF -DRECASTNAVIGATION_TESTS=OFF -DRECASTNAVIGATION_EXAMPLES=OFF";;
    zxing) flags="-DZXING_EXAMPLES=OFF -DZXING_WRITERS=OLD -DCMAKE_DISABLE_PRECOMPILE_HEADERS=ON";;
    geographic) flags="-DCONVERT_WARNINGS_TO_ERRORS=OFF -DBUILD_MANPAGES=OFF";;
    taglib) flags="-DBUILD_TESTING=OFF -DBUILD_BINDINGS=OFF";;
    haru) flags="-DLIBHPDF_EXAMPLES=OFF";;
    xlsx)
      # CMake 4 interprets "1.0" after REQUIRED as a component.
      sed -i 's/find_package(ZLIB REQUIRED "1.0")/find_package(ZLIB 1.0 REQUIRED)/' xlsx/CMakeLists.txt
      flags="-DBUILD_TESTS=OFF -DBUILD_EXAMPLES=OFF";;
    bullet) flags="-DBUILD_BULLET3=OFF -DBUILD_EXTRAS=OFF -DBUILD_UNIT_TESTS=OFF -DBUILD_BULLET2_DEMOS=OFF -DBUILD_OPENGL3_DEMOS=OFF -DBUILD_CPU_DEMOS=OFF -DUSE_GLUT=OFF";;
  esac
  cmake -S "$p" -B "$p-build" -G Ninja -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DBUILD_SHARED_LIBS=OFF -DCMAKE_BUILD_TYPE=Release -DCMAKE_EXPORT_COMPILE_COMMANDS=ON $flags > "$p.configure" 2>&1 || { tail -20 "$p.configure"; exit 1; }
  target=all; if [[ "$p" = bullet ]]; then target=BulletCollision; fi
  cmake --build "$p-build" --target "$target" -j 5 > "$p.build" 2>&1 || { tail -12 "$p.build"; exit 1; }
  echo "built $p"
done
python3 - <<'PY'
from pathlib import Path
import json
f = Path("bullet-build/compile_commands.json")
all_db = f.with_suffix(".all.json")
all_db.write_bytes(f.read_bytes())
rows = [r for r in json.loads(f.read_text()) if "CMakeFiles/BulletCollision.dir/" in r["command"]]
assert len(rows) == 97 and all("/src/BulletCollision/" in r["file"] for r in rows)
f.write_text(json.dumps(rows, indent=2))
PY
