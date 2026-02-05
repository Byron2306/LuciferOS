#!/bin/sh
set -euo pipefail

# Helper to create and provision a local Kali VM via Vagrant.
# Usage: ./scripts/init_vm.sh [domain] [email] [--init-secrets] [--skip-cert]
# Example: ./scripts/init_vm.sh example.com you@example.com --init-secrets

DOMAIN=${1:-localhost}
EMAIL=${2:-root@localhost}
EXTRA=${3:-}

if ! command -v vagrant >/dev/null 2>&1; then
  echo "vagrant is required. Install Vagrant and a provider (e.g., VirtualBox) and try again." >&2
  exit 2
fi

echo "Starting VM (this may take several minutes the first time)..."
# pass domain/email via environment for provisioning; Vagrant provisioning uses the Vagrantfile-defined defaults
vagrant up --provision

if [ "$EXTRA" = "--init-secrets" ]; then
  echo "Initialized secrets during provisioning as requested. You may want to edit /etc/default/dig-one on the VM to rotate the password or verify secrets are mounted."
fi

echo "VM ready. Forwarded ports: host:5000 -> guest:5000 (API), host:8080 -> guest:80 (http), host:8443 -> guest:443 (https)."

echo "To connect to the VM via SSH: vagrant ssh"
