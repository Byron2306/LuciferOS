#!/usr/bin/env bash
set -euo pipefail

# Create a small file that YARA rule will match ($s2 = "/dev/tcp" or $s3 = "base64 -d")
mkdir -p ./data/test
cat > ./data/test/suspect.sh <<'EOF'
#!/bin/sh
# suspicious string
echo "SGVsbG8gV29ybGQ=" | base64 -d
EOF
chmod +x ./data/test/suspect.sh

# Call the agent scan endpoint (assumes agent running and admin token set)
AGENT_URL=${AGENT_URL:-http://127.0.0.1:5001}
ADMIN_TOKEN=${CLAWDBOT_ADMIN_TOKEN:-changeme_admin}

curl -sS -X POST -H "Authorization: Bearer ${ADMIN_TOKEN}" -H "Content-Type: application/json" -d "{\"path\": \"$(pwd)/data/test/suspect.sh\"}" ${AGENT_URL}/defense/scan | jq .

echo "Scan results written to ./data/logs/defense.log (and to rec if rec_id provided)."