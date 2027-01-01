#!/usr/bin/env bash
# One offline regression + optional real cold backup and recovery drill.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
if [[ $# -gt 1 || (${1:-} != "" && ${1:-} != "--live") ]]; then
    echo 'Usage: bash scripts/verify_phase14_batch2.sh [--live]' >&2
    exit 2
fi
PYTHON=.venv/bin/python
echo '===== Full backend regression ====='
AQL_AGENT_ISOLATION=process LLM_PROVIDER=echo "$PYTHON" -m unittest discover -s tests -q
echo '===== Frontend regression ====='
(cd frontend && npm test && npm run lint && npm run build)
echo '===== Local release preflight (no installs) ====='
"$PYTHON" -m scripts.deployment_release
if [[ ${1:-} == "--live" ]]; then
    echo '===== Managed stack and operational report ====='
    bash aql status
    "$PYTHON" -m scripts.deployment_report
    echo '===== Cold backup: stopping managed services ====='
    bash aql stop
    restart_needed=true
    restart_on_exit() {
        rc=$?
        if [[ "${restart_needed:-false}" == true ]]; then
            echo 'Attempting to restart services after backup operation' >&2
            bash aql start || echo 'Restart failed; inspect logs and run bash aql start manually.' >&2
        fi
        exit "$rc"
    }
    trap restart_on_exit EXIT
    "$PYTHON" - <<'PY'
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import os
from scripts.aqlctl import ROOT,private_directory
from scripts.deployment_backup import snapshot,verify,recover
os.umask(0o077)
base=Path.home()/".local/share/aql-ai"
private_directory(base)
key=hashlib.sha256(str(ROOT).encode()).hexdigest()[:16]
saved=snapshot(ROOT/"data",base/"backups"/key)
verify(saved)
print("Verified private snapshot:",saved)
with TemporaryDirectory(dir=base,prefix="recovery-drill-") as directory:
    recover(saved,Path(directory)/"restored",ROOT/"data")
    print("Recovery drill: PASSED (live data unchanged)")
print("Temporary recovery removed; verified snapshot retained")
PY
    restart_needed=false
    echo '===== Restarting managed stack ====='
    bash aql start
    bash aql status
    "$PYTHON" -m scripts.deployment_report
    echo '===== Real local inference after restart ====='
    export LLAMA_CPP_MAX_TOKENS=128 LLAMA_CPP_TEMPERATURE=0
    "$PYTHON" -m scripts.verify_knowledge_frontend --real
    "$PYTHON" -m scripts.verify_memory_frontend --real
    "$PYTHON" -m scripts.verify_system_agents_frontend --real
else
    echo 'Real backup and recovery drill not requested.'
fi
echo 'Docker build, GitHub Actions, fresh offline installs and Playwright: NOT RUN by this script'
echo 'PHASE 14 BATCH 2 REQUESTED CHECKS: PASSED'
