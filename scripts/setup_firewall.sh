#!/bin/bash
set -e

# Firewall configuration for LuciferOS hardening
# This script configures UFW to restrict access to ports

# Install UFW if not present
if ! command -v ufw >/dev/null 2>&1; then
    echo "Installing UFW..."
    apt-get update && apt-get install -y ufw
fi

# Enable UFW
ufw --force enable

# Default policies
ufw default deny incoming
ufw default allow outgoing

# Allow SSH (assuming port 22)
ufw allow 22/tcp

# Allow HTTP (for nginx, if used)
ufw allow 80/tcp
ufw allow 443/tcp

# Allow application ports (restrict to specific IPs if possible)
# For demo, allow 5000, but in production restrict to specific IPs
# ufw allow from <trusted_ip> to any port 5000

# Allow Vault (restrict similarly)
# ufw allow from <trusted_ip> to any port 8200

# For internal services, since they're in docker network, no need to expose

echo "Firewall configured. Please review rules with 'ufw status' and adjust as needed."