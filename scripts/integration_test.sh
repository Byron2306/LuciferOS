#!/bin/sh
set -e

# Integration test for Dig One chat bridge without Docker.
# Uses CLAWDBOT_LOCAL_EXEC to avoid SSH and runs a harmless echo command.

# Start the app in background if not running
PY=/workspaces/LuciferOS/.venv/bin/python
APP=app/app.py

export CLAWDBOT_LOCAL_EXEC=true
export CLAWDBOT_REMOTE_CMD='echo "OK from mock"'
export CLAWDBOT_API_KEY='changeme'

# If an app is already running, stop it to ensure it picks up env changes
if nc -z 127.0.0.1 5000 >/dev/null 2>&1; then
  echo "Stopping existing local app to restart with CLAWDBOT_LOCAL_EXEC=true..."
  pkill -f "python .*app.py" || true
  sleep 1
fi

echo "Starting local app (with CLAWDBOT_LOCAL_EXEC=true)..."
(cd app && env CLAWDBOT_LOCAL_EXEC=true CLAWDBOT_REMOTE_CMD="$CLAWDBOT_REMOTE_CMD" CLAWDBOT_API_KEY="$CLAWDBOT_API_KEY" $PY app.py &) 
sleep 1

# call the API
res=$(curl -s -H "Content-Type: application/json" -H "X-API-Key: changeme" -X POST -d '{"message":"hello"}' http://127.0.0.1:5000/api/chat)

echo "API response: $res"

# Quick assert
echo "$res" | grep -q "OK from mock" && echo "Integration test PASSED" || (echo "Integration test FAILED" && exit 2)
