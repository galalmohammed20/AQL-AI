#!/usr/bin/env bash
# Single regression entrypoint. Browser checks require Playwright and a running local Vite.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
real=()
browser=false
for arg in "$@"; do
    case "$arg" in
        --real) real=(--real);;
        --browser) browser=true;;
        *) echo "Usage: bash scripts/verify_phase13.sh [--real] [--browser]" >&2; exit 2;;
    esac
done
bash scripts/verify_frontend_batch.sh "${real[@]}"
if "$browser"; then
    PYTHON=.venv/bin/python
    "$PYTHON" -c 'import playwright' || { echo 'Playwright is missing; install it in the project venv.' >&2; exit 1; }
    url="${AQL_FRONTEND_TEST_URL:-http://127.0.0.1:5173}"
    args=(--url "$url")
    binary=()
    if [[ -n ${AQL_BROWSER_EXECUTABLE:-} ]]; then
        binary=(--browser "$AQL_BROWSER_EXECUTABLE")
    fi
    "$PYTHON" -m scripts.verify_frontend_layout "${binary[@]}"
    for suite in frontend knowledge memory system_agents responsive; do
        "$PYTHON" -m "scripts.verify_${suite}_browser" "${args[@]}" "${binary[@]}"
    done
else
    echo 'BROWSER CHECKS NOT RUN (add --browser for full UI verification)'
fi
echo 'PHASE 13 REQUESTED CHECKS: PASSED'
