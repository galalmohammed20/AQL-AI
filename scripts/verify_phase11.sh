#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")/.."

PYTHON=".venv/bin/python"

mkdir -p data

(
    set -euo pipefail

    echo "==============================================="
    echo "AQL AI - PHASE 11 FINAL VERIFICATION"
    echo "==============================================="

    echo
    echo "===== Dependencies ====="

    "$PYTHON" -m pip check

    echo
    echo "===== Syntax Check ====="

    "$PYTHON" -m compileall -q \
        backend tests scripts

    echo
    echo "===== Automated Tests ====="

    LLM_PROVIDER=echo \
        "$PYTHON" -m coverage run \
        --branch \
        --source=backend \
        -m unittest discover -s tests -q

    echo
    echo "===== Coverage ====="

    "$PYTHON" -m coverage report -m

    echo
    echo "===== Local Model Health ====="

    curl --noproxy '*' \
        --fail \
        --silent \
        --show-error \
        http://127.0.0.1:8081/health

    echo
    echo "===== Real Agent Evaluation ====="

    LLAMA_CPP_MAX_TOKENS=192 \
    LLAMA_CPP_TEMPERATURE=0 \
        "$PYTHON" -m scripts.evaluate_agent

    echo
    echo "==============================================="
    echo "PHASE 11 FINAL VERIFICATION: PASSED"
    echo "==============================================="

) 2>&1 | tee data/phase11-verification.log
