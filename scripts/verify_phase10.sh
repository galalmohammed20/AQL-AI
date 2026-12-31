#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")/.."

PYTHON=".venv/bin/python"

mkdir -p data

(
    set -euo pipefail

    echo "==============================================="
    echo "AQL AI - PHASE 10 FINAL VERIFICATION"
    echo "==============================================="

    echo
    echo "===== Dependency Check ====="

    "$PYTHON" -m pip check

    echo
    echo "===== Python Syntax Check ====="

    "$PYTHON" -m compileall -q \
        backend tests scripts

    echo
    echo "===== Required Test Modules ====="

    for file in \
        test_rag_security.py \
        test_rag_chat_api.py \
        test_rag_streaming.py \
        test_rag_history_api.py \
        test_rag_history_security.py \
        test_trusted_rag_provider.py \
        test_citation_persistence.py
    do

        test -f "tests/$file"

        echo "$file: FOUND"

    done

    echo
    echo "===== Full Regression and Security Tests ====="

    LLM_PROVIDER=echo \
        "$PYTHON" -m coverage run \
        --branch \
        --source=backend \
        -m unittest discover \
        -s tests \
        -q

    echo
    echo "===== Coverage Report ====="

    "$PYTHON" -m coverage report -m

    echo
    echo "===== Retrieval Quality and Performance ====="

    LLM_PROVIDER=echo \
        "$PYTHON" -m scripts.evaluate_rag

    echo
    echo "===== Local Model Health ====="

    curl --noproxy '*' \
        --fail \
        --silent \
        --show-error \
        http://127.0.0.1:8081/health

    echo
    echo "===== Real RAG Inference ====="

    LLAMA_CPP_MAX_TOKENS=96 \
    LLAMA_CPP_TEMPERATURE=0 \
        "$PYTHON" -m scripts.verify_rag_inference

    echo
    echo "===== Real Streaming RAG ====="

    LLAMA_CPP_MAX_TOKENS=96 \
    LLAMA_CPP_TEMPERATURE=0 \
        "$PYTHON" -m scripts.verify_rag_streaming

    echo
    echo "===== Real Citation Persistence ====="

    LLAMA_CPP_MAX_TOKENS=96 \
    LLAMA_CPP_TEMPERATURE=0 \
        "$PYTHON" -m scripts.verify_citation_persistence

    echo
    echo "==============================================="
    echo "PHASE 10 FINAL VERIFICATION: PASSED"
    echo "==============================================="

) 2>&1 | tee data/phase10-verification.log
