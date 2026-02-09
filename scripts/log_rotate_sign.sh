#!/bin/bash
set -e

# Log rotation and signing script for LuciferOS
# Rotates logs daily and signs with COSIGN

LOG_DIR="/var/log"
REPO_LOG_DIR="./data/logs"
DATE=$(date +%Y%m%d)
BACKUP_DIR="./data/backups"

mkdir -p "$BACKUP_DIR"

# Rotate defense.log
if [ -f "$REPO_LOG_DIR/defense.log" ]; then
    mv "$REPO_LOG_DIR/defense.log" "$REPO_LOG_DIR/defense.log.$DATE"
    touch "$REPO_LOG_DIR/defense.log"
    # Sign the rotated log
    cosign sign-blob --key /run/secrets/cosign.key "$REPO_LOG_DIR/defense.log.$DATE" > "$REPO_LOG_DIR/defense.log.$DATE.sig" 2>/dev/null || echo "COSIGN signing failed, ensure key is available"
fi

# Rotate bridge_calls.log
if [ -f "$LOG_DIR/bridge_calls.log" ]; then
    mv "$LOG_DIR/bridge_calls.log" "$LOG_DIR/bridge_calls.log.$DATE"
    touch "$LOG_DIR/bridge_calls.log"
    cosign sign-blob --key /run/secrets/cosign.key "$LOG_DIR/bridge_calls.log.$DATE" > "$LOG_DIR/bridge_calls.log.$DATE.sig" 2>/dev/null || echo "COSIGN signing failed"
fi

# Offsite backup (example using rclone, assuming configured)
# rclone copy "$REPO_LOG_DIR" remote:logs-backup --include "*.log.*" --include "*.sig"

echo "Logs rotated and signed on $DATE"