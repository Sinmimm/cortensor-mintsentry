#!/usr/bin/env bash
# Offline demo loop: 3 frozen fixtures, rules-only verdicts (no model).
# SAFE (WBNB) -> CAUTION (DOTFIELD) -> REJECT (AFLY #63).
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PY:-.venv/bin/python}"
for spec in "wbnb 0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c" \
            "dotfield 0xffc521d504f20bd7bcd0871b9b39ba9501f5db2c" \
            "afly63 0xcee4d4711fce7d6d0d77e61c7a407f8ddfd4d1d3"; do
  set -- $spec
  echo "=== $1 ($2) ==="
  "$PY" -m mintsentry.cli "$2" --offline "fixtures/$1.json" \
    --auto-approve yes --out "runs/demo-$1"
done
echo "Done. Reports: runs/demo-wbnb/report.md, runs/demo-dotfield/report.md, runs/demo-afly63/report.md"
