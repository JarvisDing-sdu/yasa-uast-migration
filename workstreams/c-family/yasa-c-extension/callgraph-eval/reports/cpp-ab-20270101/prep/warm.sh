#!/bin/bash
. "$(dirname "$0")/common.sh"
for dataset in jsoncpp abseil; do
  python3.14 bench/run.py --dataset "$dataset" --pairs 1 --out "raw/warm-$dataset" || echo "$dataset non-complete, check metrics"
done
