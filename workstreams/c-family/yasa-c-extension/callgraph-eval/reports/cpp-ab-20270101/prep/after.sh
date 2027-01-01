#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
for attempt in $(seq 1 120); do
 if test -f raw/jsoncpp/10A/metrics.json && test -f raw/jsoncpp/10B/metrics.json; then break; fi
 sleep 2
done
for proj in abseil jsoncpp; do
 test "$(find "raw/$proj" -name metrics.json | wc -l | tr -d ' ')" = 20
done
sleep 3
rc=0
python3.14 -B bench/check.py > logs/parity.log 2>&1 || rc=$?
echo "parity exit=$rc"
tail -5 logs/parity.log
bash prep/regress.sh > logs/regress.log 2>&1 || rc=$?
tail -20 logs/regress.log
exit "$rc"
