#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/opt/homebrew/opt/llvm/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export PYTHONDONTWRITEBYTECODE=1
test ! -e raw || { echo 'Use a fresh extraction of this package.'; exit 1; }
bash prep/fetch.sh
bash prep/build.sh
for side in A B; do grep -q '100% tests passed' "logs/build-$side.log"; done
bash prep/install.sh > logs/install.log 2>&1
bash prep/targets.sh > logs/targets.log 2>&1
python3.14 -B prep/inputs.py
bash prep/warm.sh
bash prep/formal.sh
bash prep/after.sh
python3.14 -B bench/summary.py
python3.14 -B bench/regression_summary.py
bash prep/confirm.sh

python3.14 -B bench/independent.py
