#!/usr/bin/env bash
set -euo pipefail

# SAFE block IP script (baseline) - default: log only
# Usage: block_ip.sh <ip>
IP=${1:-}
# Prefer /var/log if writable, otherwise use repo-local data/logs
if [ -w /var/log ]; then
  LOG=/var/log/defense_actions.log
else
  mkdir -p ./data/logs || true
  LOG=./data/logs/defense_actions.log
fi
if [ -z "$IP" ]; then
  echo "Usage: $0 <ip>" >&2
  exit 2
fi

if [ "${PERFORM_ACTIONS:-false}" != "true" ]; then
  echo "[DRY-RUN] Would add iptables rule to block $IP" | tee -a "$LOG"
  exit 0
fi

# Attempt to add a conservative iptables rule
echo "Blocking IP $IP" | tee -a "$LOG"
iptables -I OUTPUT -d "$IP" -j DROP || true
iptables -I INPUT -s "$IP" -j DROP || true

echo "Block action completed for $IP" | tee -a "$LOG"
