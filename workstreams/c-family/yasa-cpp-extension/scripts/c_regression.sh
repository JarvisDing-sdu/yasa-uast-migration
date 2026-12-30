#!/usr/bin/env bash
# Compatibility command for the current sast-c benchmark.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
exec python3 "$here/c_regression.py" run "$@"
