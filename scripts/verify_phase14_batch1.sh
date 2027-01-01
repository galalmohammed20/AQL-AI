#!/usr/bin/env bash
# No downloads; lifecycle tests use synthetic subprocesses and temporary ports.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
if [[ $# -gt 1 || (${1:-} != "" && ${1:-} != "--live") ]]; then
  echo 'Usage: bash scripts/verify_phase14_batch1.sh [--live]' >&2
  exit 2
fi
PYTHON=.venv/bin/python
bash -n aql scripts/verify_phase14_batch1.sh
"$PYTHON" -m py_compile scripts/aqlctl.py
echo '===== Full backend regression including deployment lifecycle ====='
AQL_AGENT_ISOLATION=process LLM_PROVIDER=echo "$PYTHON" -m unittest discover -s tests -q
echo '===== Frontend regression ====='
(cd frontend && npm test && npm run lint && npm run build)
if [[ ${1:-} == --live ]]; then
  echo '===== Live preflight / managed readiness ====='
  bash aql doctor
  bash aql status
  echo '===== Real local inference (temporary DBs) ====='
  export LLAMA_CPP_MAX_TOKENS=128 LLAMA_CPP_TEMPERATURE=0
  "$PYTHON" -m scripts.verify_knowledge_frontend --real
  "$PYTHON" -m scripts.verify_memory_frontend --real
  "$PYTHON" -m scripts.verify_system_agents_frontend --real
else
  echo 'Live service checks not requested. Add --live after starting the stack.'
fi
echo 'PHASE 14 BATCH 1 REQUESTED CHECKS: PASSED'
