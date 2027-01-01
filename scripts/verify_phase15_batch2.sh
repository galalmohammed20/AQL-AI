#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
if [[ $# -gt 1 || (${1:-} != "" && ${1:-} != "--live") ]]; then
    echo 'Usage: bash scripts/verify_phase15_batch2.sh [--live]' >&2
    exit 2
fi
bash scripts/verify_phase15_batch1.sh "$@"
.venv/bin/python -m scripts.benchmark_phase15_final "$@"
echo 'PHASE 15 BATCH 2 REQUESTED CHECKS: PASSED'
