#!/bin/sh
set -eu

# Simple helper to insert secrets from .env into Vault KV v2 paths
# Usage: VAULT_ADDR=http://127.0.0.1:8200 VAULT_TOKEN=devroot ./scripts/vault_init.sh

VAULT_ADDR=${VAULT_ADDR:-http://127.0.0.1:8200}
VAULT_TOKEN=${VAULT_TOKEN:-}
KV_PATH=${KV_PATH:-secret}

if [ -z "$VAULT_TOKEN" ]; then
  echo "Set VAULT_TOKEN to your Vault token (or set VAULT_DEV_ROOT_TOKEN_ID in compose)" >&2
  exit 2
fi

# load .env if present
set -o allexport
[ -f .env ] && . .env || true
set +o allexport

# helper to write a single secret key
vault_write(){
  key=$1
  val=$2
  echo "Writing $key to Vault at $KV_PATH/$key"
  curl -sS --request POST --header "X-Vault-Token: $VAULT_TOKEN" --data "{\"data\":{\"value\":\"$val\"}}" $VAULT_ADDR/v1/$KV_PATH/data/$key >/dev/null
}

# map env vars to vault keys
[ -n "${CLAWDBOT_API_KEY:-}" ] && vault_write CLAWDBOT_API_KEY "$CLAWDBOT_API_KEY"
[ -n "${CLAWDBOT_ADMIN_TOKEN:-}" ] && vault_write CLAWDBOT_ADMIN_TOKEN "$CLAWDBOT_ADMIN_TOKEN"
[ -n "${CLAWDBOT_UI_TOKEN:-}" ] && vault_write CLAWDBOT_UI_TOKEN "$CLAWDBOT_UI_TOKEN"
# for SSH private key, store as value (make sure to escape newlines)
if [ -f ./secrets/clawdbot_key ]; then
  vault_write CLAWDBOT_SSH_KEY "$(awk '{printf "%s\\n", $0}' ./secrets/clawdbot_key)"
fi

echo "Vault init complete."