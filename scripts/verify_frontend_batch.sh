#!/usr/bin/env bash
# Run a single batch of regressions plus optional local real-model checks.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
if [[ $# -gt 1 || (${1:-} != "" && ${1:-} != "--real") ]]; then
    echo "Usage: bash scripts/verify_frontend_batch.sh [--real]" >&2
    exit 2
fi
PYTHON=.venv/bin/python
if [[ ! -x "$PYTHON" ]]; then
    echo 'Project .venv/bin/python is missing.' >&2
    exit 1
fi
echo '===== Backend full regression ====='
AQL_AGENT_ISOLATION=process LLM_PROVIDER=echo "$PYTHON" -m unittest discover -s tests -q
echo '===== Knowledge + Memory integration ====='
LLM_PROVIDER=echo "$PYTHON" -m scripts.verify_knowledge_frontend
LLM_PROVIDER=echo "$PYTHON" -m scripts.verify_memory_frontend
echo '===== System + Agents + routing integration ====='
AQL_AGENT_ISOLATION=process LLM_PROVIDER=echo "$PYTHON" -m scripts.verify_system_agents_frontend
echo '===== Frontend tests / lint / production build ====='
(cd frontend && npm test && npm run lint && npm run build)
if [[ ${1:-} == "--real" ]]; then
    echo '===== Real local model; cloud remains mocked ====='
    export LLAMA_CPP_MAX_TOKENS="${LLAMA_CPP_MAX_TOKENS:-128}"
    export LLAMA_CPP_TEMPERATURE="${LLAMA_CPP_TEMPERATURE:-0}"
    "$PYTHON" -m scripts.verify_knowledge_frontend --real
    "$PYTHON" -m scripts.verify_memory_frontend --real
    "$PYTHON" -m scripts.verify_system_agents_frontend --real
fi
echo 'AQL AI FRONTEND BATCH: PASSED'
