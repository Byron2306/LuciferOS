#!/usr/bin/env bash
set -euo pipefail

# Simple smoke test that runs the adapter and mock model locally (non-container) to validate policy enforcement
PYTHON=$(command -v python3 || true)
if [[ -z "$PYTHON" ]]; then
  echo "Python3 required"; exit 2
fi

# Start mock model
$PYTHON metatron/ollama_model.py >/tmp/ollama.log 2>&1 &
OLLAMA_PID=$!
sleep 1

# Start adapter
$PYTHON metatron/ollama_adapter.py >/tmp/adapter.log 2>&1 &
ADAPTER_PID=$!
sleep 1

# Query adapter directly
echo "--- Query adapter directly ---"
curl -s -X POST http://127.0.0.1:5010/metatron/ollama/query -H "Content-Type: application/json" -H "Authorization: Bearer ${CLAWDBOT_ADMIN_TOKEN:-changeme_admin}" -d '{"model":"LocalOllama","prompt":"What suspicious indicators to check?","mode":"tool-suggest-with-approval"}' | jq . || true

# Query via defense agent proxy (if agent running locally)
echo "--- Query via defense agent proxy ---"
curl -s -X POST http://127.0.0.1:5001/metatron/ollama/proxy -H "Content-Type: application/json" -H "Authorization: Bearer ${CLAWDBOT_ADMIN_TOKEN:-changeme_admin}" -d '{"model":"LocalOllama","prompt":"Give a safe remediation plan","mode":"tool-suggest-with-approval"}' | jq . || true

kill $OLLAMA_PID $ADAPTER_PID || true
