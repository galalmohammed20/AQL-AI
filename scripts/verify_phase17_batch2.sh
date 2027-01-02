#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
if [[ $# -gt 1 || (${1:-} != "" && ${1:-} != "--live") ]]; then
    echo 'Usage: bash scripts/verify_phase17_batch2.sh [--live]' >&2
    exit 2
fi
export AQL_LOCAL_PROMPT_PROFILE=baseline AQL_RAG_QUERY_PROFILE=original AQL_AGENT_CIDR_PROFILE=model
if [[ ${1:-} == --live ]]; then
    curl --noproxy '*' --fail --silent --show-error --max-time 5 http://127.0.0.1:8081/health >/dev/null || {
        echo 'Start local services first: bash aql start' >&2; exit 1;
    }
fi
echo '===== Backend regression ====='
AQL_AGENT_ISOLATION=process LLM_PROVIDER=echo .venv/bin/python -m unittest discover -s tests -q
echo '===== Frontend regression ====='
(cd frontend && npm test && npm run lint && npm run build)
echo '===== Retrieval, agent and RAG evaluation ====='
.venv/bin/python -m scripts.evaluate_phase17_final "$@"
echo 'PHASE 17 BATCH 2 HARNESS CHECKS COMPLETED'
