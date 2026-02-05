#!/bin/sh
set -eu

# Usage: ensure_known_hosts.sh <host> [port]
# Tries multiple methods to fetch the SSH host key and write ./secrets/known_hosts

HOST=${1:-}
PORT=${2:-22}
OUT=./secrets/known_hosts

if [ -z "$HOST" ]; then
  echo "Usage: $0 <host> [port]" >&2
  exit 2
fi

mkdir -p ./secrets

fetch_with_ssh_keyscan() {
  echo "Attempting ssh-keyscan $HOST:$PORT..."
  if command -v ssh-keyscan >/dev/null 2>&1; then
    ssh-keyscan -p "$PORT" "$HOST" 2>/dev/null
    return 0
  fi
  return 1
}

fetch_with_torsocks() {
  if command -v torsocks >/dev/null 2>&1 && command -v ssh-keyscan >/dev/null 2>&1; then
    echo "Attempting torsocks ssh-keyscan $HOST:$PORT..."
    torsocks ssh-keyscan -p "$PORT" "$HOST" 2>/dev/null
    return 0
  fi
  return 1
}

fetch_from_mock_wsl() {
  # If docker is available and there is a container named mock-wsl, ask it for its host key
  if command -v docker >/dev/null 2>&1 && docker ps --format '{{.Names}}' | grep -q '^mock-wsl$'; then
    echo "Attempting docker exec mock-wsl ssh-keyscan 127.0.0.1:22..."
    docker exec mock-wsl ssh-keyscan -p 22 127.0.0.1 2>/dev/null | sed "s/127.0.0.1/$HOST/"
    return 0
  fi
  return 1
}

# Try direct fetch
if out=$(fetch_with_ssh_keyscan); then
  echo "$out" > "$OUT"
  chmod 644 "$OUT" || true
  echo "Wrote $OUT"
  exit 0
fi

# Try torsocks (for .onion hosts)
if out=$(fetch_with_torsocks); then
  echo "$out" > "$OUT"
  chmod 644 "$OUT" || true
  echo "Wrote $OUT (via torsocks)"
  exit 0
fi

# Try docker mock fallback
if out=$(fetch_from_mock_wsl); then
  echo "$out" > "$OUT"
  chmod 644 "$OUT" || true
  echo "Wrote $OUT (from mock-wsl)"
  exit 0
fi

echo "Failed to fetch host key for $HOST (tried ssh-keyscan, torsocks, docker mock)." >&2
exit 1
