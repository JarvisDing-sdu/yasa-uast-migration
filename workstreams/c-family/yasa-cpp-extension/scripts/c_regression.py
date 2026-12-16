#!/usr/bin/env python3
"""Forward the existing sast-c command to the shared c-cpp test entry."""
import argparse
import os
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["run"])
    parser.add_argument("out", type=Path, help="new or empty output directory")
    args = parser.parse_args()
    root = Path(os.environ.get("YASA_ROOT", Path(__file__).resolve().parents[4]))
    return subprocess.call(
        ["npm", "run", "test-c-cpp", "--", str(args.out.resolve())], cwd=root / "engine"
    )


if __name__ == "__main__":
    raise SystemExit(main())
