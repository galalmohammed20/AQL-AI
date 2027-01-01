#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
if [[ $# -gt 1 || (${1:-} != "" && ${1:-} != "--live") ]]; then
    echo 'Usage: bash scripts/verify_phase15_batch1.sh [--live]' >&2
    exit 2
fi
PYTHON=.venv/bin/python
echo '===== Backend regression ====='
AQL_AGENT_ISOLATION=process LLM_PROVIDER=echo "$PYTHON" -m unittest discover -s tests -q
echo '===== Frontend regression ====='
(cd frontend && npm test && npm run lint && npm run build)
echo '===== Token count comparison ====='
"$PYTHON" -m scripts.benchmark_phase15 "$@"
if [[ ${1:-} == "--live" ]]; then
    echo '===== Real local quality and feature regression ====='
    export LLM_PROVIDER=llama_cpp CLOUD_ENABLED=false LLAMA_CPP_BASE_URL=http://127.0.0.1:8081 LLAMA_CPP_MODEL=qwen2.5-0.5b-instruct
    export LLAMA_CPP_MAX_TOKENS=128 LLAMA_CPP_TEMPERATURE=0
    "$PYTHON" -m scripts.verify_knowledge_frontend --real
    "$PYTHON" -m scripts.verify_memory_frontend --real
    "$PYTHON" -m scripts.verify_system_agents_frontend --real
else
    echo 'Live inference/benchmark explicitly not requested.'
fi
echo 'PHASE 15 BATCH 1 REQUESTED CHECKS: PASSED'
