#!/bin/bash
. "$(dirname "$0")/common.sh"
test "$(git -C A/engine rev-parse HEAD)" = b29dc6f97368076c1b846d3986821f96522b8694
test "$(git -C B/engine rev-parse HEAD)" = eceaf8f5253025efe365b8ae513134b5996657bb
for side in A B; do
  test "$(git -C "$side/uast" rev-parse HEAD)" = 6f10528fa45e98312279163ffefbcd25cb128758
  git -C "$side/engine" diff --quiet HEAD --
  git -C "$side/uast" diff --quiet HEAD --
done
for dataset in abseil jsoncpp; do
  python3.14 bench/run.py --dataset "$dataset" --pairs 10 --out "raw/$dataset" || echo "$dataset has non-complete results, check metrics"
done
