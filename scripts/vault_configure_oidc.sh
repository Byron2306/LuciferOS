#!/bin/sh
set -eu

# Configure Vault JWT/OIDC auth method to accept GitHub Actions OIDC tokens.
# Usage: VAULT_ADDR=http://127.0.0.1:8200 VAULT_TOKEN=<root> ./scripts/vault_configure_oidc.sh <role-name> <allowed-repo>
# Example: ./scripts/vault_configure_oidc.sh gh-actions myorg/myrepo

ROLE_NAME=${1:-gh-actions}
ALLOWED_REPO=${2:-}
if [ -z "$ALLOWED_REPO" ]; then
  echo "Usage: $0 <role-name> <allowed-repo> (e.g., myorg/myrepo)" >&2
  exit 2
fi

VAULT_ADDR=${VAULT_ADDR:-http://127.0.0.1:8200}
VAULT_TOKEN=${VAULT_TOKEN:-}
if [ -z "$VAULT_TOKEN" ]; then
  echo "Set VAULT_TOKEN environment variable to a token with policy write capabilities." >&2
  exit 2
fi

# Enable jwt auth at auth/jwt if not enabled
curl -sS --header "X-Vault-Token: $VAULT_TOKEN" --request POST --data '{"type":"jwt"}' $VAULT_ADDR/v1/sys/auth/jwt || true

# Configure the JWT auth to accept GitHub Actions tokens
curl -sS --header "X-Vault-Token: $VAULT_TOKEN" --request POST --data '{"jwt_validation_pubkeys": [], "bound_issuer": "https://token.actions.githubusercontent.com", "oidc_discovery_url": "https://token.actions.githubusercontent.com", "token_ttl": "1h", "token_max_ttl": "4h"}' $VAULT_ADDR/v1/auth/jwt/config

# Create a role that allows tokens to be minted for the given repo
# The role document uses a bound claim to match the repository in the sub claim
cat > /tmp/role.json <<EOF
{
  "role_type": "jwt",
  "bound_audiences": ["api://AzureADTokenExchange"],
  "user_claim": "sub",
  "bound_subject": "repo:${ALLOWED_REPO}",
  "policies": ["digone-read"],
  "token_ttl": "1h",
  "token_max_ttl": "4h"
}
EOF

curl -sS --header "X-Vault-Token: $VAULT_TOKEN" --request POST --data @/tmp/role.json $VAULT_ADDR/v1/auth/jwt/role/$ROLE_NAME

echo "Configured JWT auth and role '$ROLE_NAME' for repo '$ALLOWED_REPO'."

echo "Note: For GitHub Actions OIDC to work with Vault, you do not need to store long-lived secrets in GitHub; the action will request an OIDC token and Vault can mint short-lived Vault tokens based on this role. Complete any necessary setup in Vault UI if required."