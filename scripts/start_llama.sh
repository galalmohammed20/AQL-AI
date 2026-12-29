#!/usr/bin/env bash

set -euo pipefail

RUNTIME="/mnt/e/AQL-Runtime/llama.cpp-b13368/llama-b13368"

LIB_DIR="/mnt/e/AQL-Runtime/dependencies/libgomp/extracted/usr/lib/x86_64-linux-gnu"

MODEL="/mnt/e/AQL-Models/gguf/qwen2.5-0.5b-instruct-q4_k_m.gguf"

THREADS="${AQL_LLAMA_THREADS:-4}"
CONTEXT="${AQL_LLAMA_CONTEXT:-2048}"

[[ "$THREADS" =~ ^[1-9][0-9]*$ ]] || exit 1
[[ "$CONTEXT" =~ ^[1-9][0-9]*$ ]] || exit 1

API_KEY_FILE="$HOME/.config/aql-ai/llama-api.key"

if [ ! -s "$API_KEY_FILE" ]; then
    echo "Local API key file missing"
    exit 1
fi

export LD_LIBRARY_PATH="$LIB_DIR${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"

test -x "$RUNTIME/llama-server"
test -r "$MODEL"

echo "====================================="
echo "AQL AI - Local Inference Server"
echo "Runtime: llama.cpp"
echo "Host: 127.0.0.1"
echo "Port: 8081"
echo "Mode: CPU"
echo "====================================="

exec "$RUNTIME/llama-server" \
    -m "$MODEL" \
    --alias qwen2.5-0.5b-instruct \
    --api-key-file "$API_KEY_FILE" \
    --cors-origins localhost \
    --no-cors-credentials \
    --offline \
    --host 127.0.0.1 \
    --port 8081 \
    -ngl 0 \
    -t "$THREADS" \
    -c "$CONTEXT" \
    -np 1
