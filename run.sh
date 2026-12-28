#!/usr/bin/env bash
# Cross-platform launcher wrapper. Setup logic lives in run.py.
cd "$(dirname "$0")" || exit 1
if command -v python3 >/dev/null 2>&1; then
  exec python3 run.py "$@"
elif command -v python >/dev/null 2>&1; then
  exec python run.py "$@"
else
  echo "Python 3 was not found. Install it from https://www.python.org/downloads/ and try again." >&2
  exit 1
fi
