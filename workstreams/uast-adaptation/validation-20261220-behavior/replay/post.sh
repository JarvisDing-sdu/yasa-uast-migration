#!/usr/bin/env bash
# Same frozen sources and profiles, including all earlier failing cases.
set -euo pipefail
L=$1
engine=$2
cd "$(dirname "$0")"
export BEHAVIOR_JOBS="${BEHAVIOR_JOBS:-3}"
for mode in auto off; do
  export BEHAVIOR_EXPORT="$mode"
  for g in move blind dev combo units numbers unseen timeline grid; do
    case "$g" in
      numbers|unseen)
        n=ints; [[ "$g" != unseen ]] || n=fresh
        run="$L/${n}10$mode"
        cmd=(numeric.py run "$L/$g" "$engine" "$run" "$mode");;
      timeline|grid)
        folder=$L; [[ "$g" != grid ]] || folder="$L/grid"
        run="$folder/visits10$mode"
        cmd=(timeline.py run "$folder/timeline" "$engine" "$run" "$mode");;
      units)
        run="$L/check10-$mode-$g"
        cmd=(multifile.py analyze "$L/$g" "$engine" "$run");;
      *)
        run="$L/check10-$mode-$g"
        cmd=(compare.py "$L/$g" "$engine" "$run");;
    esac
    echo "$mode $g"
    if [[ ! -d "$run" ]]; then
      python3 -B "${cmd[@]}" > "$run.log" 2>&1 || { tail -15 "$run.log"; exit 1; }
    fi
    test -s "$run/results.json"
    tail -1 "$run.log"
  done
done
