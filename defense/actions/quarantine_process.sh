#!/usr/bin/env bash
set -euo pipefail

# SAFE quarantine script (baseline) - default: log only
# Usage: quarantine_process.sh <pid>
PID=${1:-}
# Prefer /var/log if writable, otherwise use repo-local data/logs
if [ -w /var/log ]; then
  LOG=/var/log/defense_actions.log
else
  mkdir -p ./data/logs || true
  LOG=./data/logs/defense_actions.log
fi
if [ -z "$PID" ]; then
  echo "Usage: $0 <pid>" >&2
  exit 2
fi

if [ "${PERFORM_ACTIONS:-false}" != "true" ]; then
  echo "[DRY-RUN] Would quarantine PID $PID" | tee -a "$LOG"
  exit 0
fi

# Attempt a conservative quarantine: stop the process and move binary to quarantine (best-effort)
echo "Quarantining PID $PID" | tee -a "$LOG"
kill -STOP "$PID" || true
BIN=$(readlink -f /proc/$PID/exe 2>/dev/null || true)
if [ -n "$BIN" ] && [ -f "$BIN" ]; then
  mkdir -p /var/quarantine
  cp "$BIN" /var/quarantine/ || true
  chmod 600 /var/quarantine/$(basename "$BIN") || true
  echo "Binary copied to /var/quarantine/" | tee -a "$LOG"
fi

echo "Quarantine action completed for $PID" | tee -a "$LOG"
