#!/bin/sh
set -e

# Create secrets dir and generate an ed25519 keypair if missing
mkdir -p ./secrets
if [ ! -f ./secrets/clawdbot_key ]; then
  echo "Generating SSH keypair at ./secrets/clawdbot_key"
  umask 077
  ssh-keygen -t ed25519 -f ./secrets/clawdbot_key -N '' -q
  echo "Generated ./secrets/clawdbot_key and ./secrets/clawdbot_key.pub"
else
  echo "SSH key already exists at ./secrets/clawdbot_key"
fi

if [ ! -f ./secrets/known_hosts ]; then
  echo "No known_hosts present; create ./secrets/known_hosts if you want host-key verification enabled"
fi

chmod 600 ./secrets/clawdbot_key || true
chmod 644 ./secrets/clawdbot_key.pub || true

echo "Secrets directory is ready. Public key:" 
cat ./secrets/clawdbot_key.pub || true
