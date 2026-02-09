#!/usr/bin/env bash
set -euo pipefail

# Simulate a Falco event, then submit multiple approvals to trigger auto-remediation (if enabled)
AGENT_URL=${AGENT_URL:-http://127.0.0.1:5001}
ADMIN_TOKEN=${CLAWDBOT_ADMIN_TOKEN:-changeme_admin}

cat > /tmp/falco.json <<'EOF'
{ "output": "Suspicious shell execution in /tmp (user=root)", "priority": "CRITICAL", "proc": { "pid": 99999 }}
EOF

curl -sS -X POST -H "Content-Type: application/json" --data @/tmp/falco.json ${AGENT_URL}/defense/webhook
sleep 1
recs=$(curl -s ${AGENT_URL}/defense/recommendations)
recid=$(echo "$recs" | jq -r '.[0].id')
if [ -z "$recid" ] || [ "$recid" = "null" ]; then
  echo "No recommendation found"; exit 2
fi

echo "Rec ID: $recid"

# First approval
curl -sS -X POST -H "Content-Type: application/json" -H "Authorization: Bearer ${ADMIN_TOKEN}" -d "{\"id\": \"${recid}\", \"by\": \"admin1\"}" ${AGENT_URL}/defense/approve
sleep 1
# Second approval (to satisfy REQUIRED_APPROVALS>1)
curl -sS -X POST -H "Content-Type: application/json" -H "Authorization: Bearer ${ADMIN_TOKEN}" -d "{\"id\": \"${recid}\", \"by\": \"admin2\"}" ${AGENT_URL}/defense/approve
sleep 1

# Check actions log
echo "Actions log:"; tail -n 50 /var/log/defense_actions.log || true
