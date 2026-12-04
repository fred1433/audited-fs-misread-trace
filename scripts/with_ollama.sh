#!/bin/bash
# Start a private Ollama server on 127.0.0.1:11435 for the duration of one command, then stop it.
set -euo pipefail
mkdir -p work
OLLAMA_NO_CLOUD=1 OLLAMA_HOST=127.0.0.1:11435 ollama serve > work/ollama.log 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null; wait "$pid" 2>/dev/null || true' EXIT
for _ in $(seq 1 60); do
  curl -fsS http://127.0.0.1:11435/api/version > /dev/null 2>&1 && break
  sleep 0.5
done
"$@"
