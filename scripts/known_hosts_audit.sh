#!/bin/sh#!/bin/sh


























fi  echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) audit: hostkey change $HOST $fp" >> ./data/logs/bridge_calls.log || true  # also append to bridge_calls.log for audit  echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) CHANGED $HOST $fp" >> $OUTif [ "$fp" != "$last_fp" ]; thenlast_fp=$(tail -n 1 $OUT | awk '{print $3}' || true)fp=$(printf "%s\n" "$cur" | ssh-keygen -lf - | awk '{print $2}' || true)# compute fingerprintfi  exit 0  echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) ERROR: failed to fetch host key for $HOST" >> $OUTif [ -z "$cur" ]; thencur=$(ssh-keyscan -p $PORT $HOST 2>/dev/null | head -n1 || true)# fetch current host keymkdir -p ./data/logsOUT=./data/logs/known_hosts_audit.logPORT=${CLAWDBOT_SSH_PORT:-22}HOST=${CLAWDBOT_ONION:-127.0.0.1}set -eset -e

HOST=${CLAWDBOT_ONION:-127.0.0.1}
PORT=${CLAWDBOT_SSH_PORT:-22}
OUT=./data/logs/known_hosts_audit.log

mkdir -p ./data/logs

# fetch current host key
cur=$(ssh-keyscan -p $PORT $HOST 2>/dev/null | head -n1 || true)
if [ -z "$cur" ]; then
  echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) ERROR: failed to fetch host key for $HOST" >> $OUT
  exit 0
fi

# compute fingerprint
fp=$(printf "%s\n" "$cur" | ssh-keygen -lf - | awk '{print $2}' || true)

last_fp=$(tail -n 1 $OUT | awk '{print $3}' || true)

if [ "$fp" != "$last_fp" ]; then
  echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) CHANGED $HOST $fp" >> $OUT
  # also append to bridge_calls.log for audit
  echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) audit: hostkey change $HOST $fp" >> ./data/logs/bridge_calls.log || true
  # send a JSON event to local Logstash TCP input (port 5000)
  event=$(printf '{"timestamp":"%s","event":"hostkey_change","host":"%s","fingerprint":"%s"}\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$HOST" "$fp")
  if command -v nc >/dev/null 2>&1; then
    printf "%s" "$event" | nc -w 3 127.0.0.1 5000 || true
  fi
fi

