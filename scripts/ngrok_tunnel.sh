#!/usr/bin/env bash
# Helper to start ngrok tunnels for Metatron services
# Requires: 'ngrok' installed and NGROK_AUTH_TOKEN env var set or 'ngrok config add-authtoken <token>' executed once
# Usage: NGROK_PORTS="5000 5001 5010" ./scripts/ngrok_tunnel.sh
set -euo pipefail
PORTS=${NGROK_PORTS:-"5000"}
NGROK_BIN=${NGROK_BIN:-ngrok}
if ! command -v "$NGROK_BIN" >/dev/null 2>&1; then
  echo "ngrok not found. Install from https://ngrok.com/download and ensure it's on PATH" >&2
  exit 1
fi
for p in $PORTS; do
  echo "Starting ngrok http tunnel for port $p"
  # start in background and write PID
  ($NGROK_BIN http $p --log=stdout > /tmp/ngrok_$p.log 2>&1) &
  echo $! > /tmp/ngrok_$p.pid
  sleep 0.5
done

echo "Tunnels started. Inspect /tmp/ngrok_<port>.log for public URL lines or run: tail -F /tmp/ngrok_* ."
