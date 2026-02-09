#!/usr/bin/env bash
set -euo pipefail

# Run this locally (requires docker compose up with falco and dig-one-agent running)
# This script simulates a Falco trigger and verifies the agent recorded the recommendation

. .venv/bin/activate 2>/dev/null || true

AGENT_URL=${AGENT_URL:-http://127.0.0.1:5001}
ADMIN_TOKEN=${CLAWDBOT_ADMIN_TOKEN:-changeme_admin}

# run the simulation
./scripts/simulate_falco_trigger.sh

# wait a moment for ingestion
sleep 3

# fetch recommendations
recs=$(curl -s ${AGENT_URL}/defense/recommendations || true)

echo "Recommendations: $recs"

if echo "$recs" | grep -q "Suspicious"; then
  echo "Integration check: found suspicious recommendation ✅"
  exit 0
else
  echo "Integration check: no recommendation found — check Falco/agent logs" >&2
  exit 2
fi
