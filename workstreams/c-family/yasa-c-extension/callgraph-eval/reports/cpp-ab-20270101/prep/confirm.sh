#!/bin/bash
. "$(dirname "$0")/common.sh"
for side in A B; do
 for suite in clang-engine mixed-cli mixed-regressions cpp review-regressions; do
   test -e "raw/regression/$side-$suite/exit"
 done
done
test ! -e raw/jsoncpp/11A
# Same active report path, warm-up AB 11 is not included, then BA AB x5.
python3.14 bench/run.py --dataset jsoncpp --start 11 --pairs 1 --out raw/jsoncpp || test "$?" = 1
python3.14 bench/run.py --dataset jsoncpp --start 12 --pairs 10 --out raw/jsoncpp || test "$?" = 1
python3.14 -B bench/confirm.py
