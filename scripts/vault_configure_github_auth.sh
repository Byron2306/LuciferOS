#!/bin/sh
set -eu

# Configure Vault for GitHub or OIDC auth and create a policy allowing read to 'secret/data/*'
# Usage: VAULT_ADDR=... VAULT_TOKEN=... ./scripts/vault_configure_github_auth.sh --github <org>

if [ "$#" -lt 2 ]; then
  echo "Usage: $0 --github <github-org>" >&2
  exit 2
fi

VAULT_ADDR=${VAULT_ADDR:-http://127.0.0.1:8200}
VAULT_TOKEN=${VAULT_TOKEN:-}
GITHUB_ORG=${2:-}

if [ -z "$VAULT_TOKEN" ]; then
  echo "Set VAULT_TOKEN environment variable (root token)" >&2
  exit 2
fi

# Create a policy
echo "Creating policy 'digone-read'..."
cat > /tmp/digone_policy.hcl <<'HCL'
path "secret/data/*" {
  capabilities = ["read", "list"]
}
HCL

curl -sS --header "X-Vault-Token: $VAULT_TOKEN" --request POST --data @/tmp/digone_policy.hcl $VAULT_ADDR/v1/sys/policy/digone-read >/dev/null

# Enable GitHub auth method
echo "Enabling GitHub auth method..."
curl -sS --header "X-Vault-Token: $VAULT_TOKEN" --request POST --data '{"type":"github"}' $VAULT_ADDR/v1/sys/auth/github >/dev/null || true

# Configure a role mapping for org -> policy
# NOTE: Vault's GitHub auth requires a GitHub org token to map memberships; this step assumes the operator configures proper GitHub org settings in Vault UI or via further steps.
# Create a role (example)
curl -sS --header "X-Vault-Token: $VAULT_TOKEN" --request POST --data "{\"name\": \"digone-role\", \"organization\": \"$GITHUB_ORG\", \"policies\": \"digone-read\"}" $VAULT_ADDR/v1/auth/github/map/teams/digone || true

echo "Vault configured for GitHub auth (example). Please complete the org app installation in Vault UI and adjust role mapping as needed."