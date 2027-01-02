#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
if [[ $# -gt 1 || (${1:-} != "" && ${1:-} != "--live") ]]; then
    echo 'Usage: bash scripts/verify_phase16_batch2.sh [--live]' >&2
    exit 2
fi
echo '===== Backend regression ====='
AQL_AGENT_ISOLATION=process LLM_PROVIDER=echo .venv/bin/python -m unittest discover -s tests -q
echo '===== Frontend regression ====='
(cd frontend && npm test && npm run lint && npm run build)
echo '===== Quality evaluation and paired baseline comparison ====='
.venv/bin/python -m scripts.evaluate_phase16_final "$@"
echo 'PHASE 16 BATCH 2 HARNESS CHECKS COMPLETED'
