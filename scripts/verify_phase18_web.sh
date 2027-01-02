#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
AQL_AGENT_ISOLATION=process LLM_PROVIDER=echo .venv/bin/python -m unittest discover -s tests -q
(
  cd frontend
  npm test
  npm run lint
  npm run build
)
echo "PHASE 18 WEB REGRESSION PASSED"
echo "Browser installation and real inference are separate checks."
