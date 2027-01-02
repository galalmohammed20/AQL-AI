#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
if [[ $# -gt 1 || (${1:-} != "" && ${1:-} != "--live") ]]; then
    echo 'Usage: bash scripts/verify_phase17_batch1.sh [--live]' >&2
    exit 2
fi
export AQL_LOCAL_PROMPT_PROFILE=baseline
echo '===== Backend regression ====='
AQL_AGENT_ISOLATION=process LLM_PROVIDER=echo .venv/bin/python -m unittest discover -s tests -q
echo '===== Frontend regression ====='
(cd frontend && npm test && npm run lint && npm run build)
echo '===== Paired prompt engineering evaluation ====='
.venv/bin/python -m scripts.evaluate_phase17 "$@"
echo 'PHASE 17 BATCH 1 HARNESS CHECKS COMPLETED'
