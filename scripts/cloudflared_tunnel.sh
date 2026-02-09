#!/usr/bin/env bash
# Helper to run cloudflared tunnel for Metatron services
# Requires: cloudflared installed and login configured via: cloudflared tunnel login
# Usage: PORT=5000 ./scripts/cloudflared_tunnel.sh
set -euo pipefail
PORT=${PORT:-5000}
if ! command -v cloudflared >/dev/null 2>&1; then
  echo "cloudflared not found. Install per https://developers.cloudflare.com/cloudflare-one/connections/connect-apps/install-and-setup/" >&2
  exit 1
fi
# Run a quick tunnel for a single port
echo "Starting cloudflared tunnel to http://localhost:$PORT"
cloudflared tunnel --url http://localhost:$PORT --logfile /tmp/cloudflared_$PORT.log &
echo $! > /tmp/cloudflared_$PORT.pid
echo "Started cloudflared, pid $(cat /tmp/cloudflared_$PORT.pid). See /tmp/cloudflared_$PORT.log for status and assigned URL"
