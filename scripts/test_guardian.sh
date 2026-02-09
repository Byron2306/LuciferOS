#!/usr/bin/env bash
set -euo pipefail

# Simple guardian test: modify a critical file and then call repair
PYTHON=$(command -v python3 || true)
if [[ -z "$PYTHON" ]]; then
  echo "Python3 required"; exit 2
fi

# Start guardian
$PYTHON metatron/guardian.py >/tmp/guardian.log 2>&1 &
G_PID=$!
sleep 1

# Corrupt a critical file (backup first)
cp defense/agent.py /tmp/agent.bak
echo "// tamper" >> defense/agent.py
sleep 2

# Call repair (should copy from golden but golden is empty in scaffold)
curl -s -X POST -H "Authorization: Bearer changeme_admin" http://127.0.0.1:5011/guardian/repair | jq .

# Restore backup to leave tree unchanged
mv /tmp/agent.bak defense/agent.py || true
kill $G_PID || true
