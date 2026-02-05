#!/bin/sh
set -euo pipefail

# Provision a Kali-like VM to run LuciferOS and an nginx reverse proxy with TLS
# Usage: sudo ./deploy/provision_kali.sh example.com admin@example.com
# Requires: internet access and root privileges

DOMAIN=${1:-}
EMAIL=${2:-}

if [ -z "$DOMAIN" ] || [ -z "$EMAIL" ]; then
  echo "Usage: $0 <your-domain> <email-for-lets-encrypt>"
  exit 2
fi

echo "Updating apt and installing prerequisites..."
apt-get update
apt-get install -y --no-install-recommends docker.io docker-compose nginx certbot python3-certbot-nginx curl

# Install gocryptfs for encrypted secrets support
if ! command -v gocryptfs >/dev/null 2>&1; then
  echo "Installing gocryptfs for encrypted secrets support"
  apt-get install -y --no-install-recommends gocryptfs || true
fi

# Start and enable docker
systemctl enable --now docker

# Add current user to docker group (optional)
if [ -n "$SUDO_USER" ]; then
  usermod -aG docker "$SUDO_USER" || true
fi

# Ensure repo is in /opt/luciferos if not already
REPO_DIR=/opt/LuciferOS
if [ ! -d "$REPO_DIR" ]; then
  echo "Cloning repository to $REPO_DIR"
  git clone "$(pwd)" "$REPO_DIR" || (mkdir -p "$REPO_DIR" && cp -r . "$REPO_DIR")
fi

# Optionally initialize an encrypted secrets store and configure systemd
# If the third argument is '--init-secrets' we will generate a random password,
# initialize gocryptfs non-interactively, and create /etc/default/dig-one
INIT_SECRETS_ARG=${3:-}
if [ "${INIT_SECRETS_ARG}" = "--init-secrets" ]; then
  echo "Initializing encrypted secrets during provisioning..."
  # generate a strong random password
  SECPASS=$(openssl rand -hex 24)
  # write to /etc/default/dig-one for the secrets-mount.service
  echo "SECRETS_PASSWORD=${SECPASS}" > /etc/default/dig-one
  chmod 600 /etc/default/dig-one
  echo "SECRETS_PASSWORD written to /etc/default/dig-one (root only)"

  # Initialize the encrypted store non-interactively
  # the helper expects the env var name passed as --password-env
  export SECRETS_PASSWORD=${SECPASS}
  $REPO_DIR/scripts/setup_encrypted_secrets.sh --password-env SECRETS_PASSWORD --init || true

  # enable and start the secrets mount service so it will mount at boot
  if [ -f "$REPO_DIR/deploy/secrets-mount.service" ]; then
    cp "$REPO_DIR/deploy/secrets-mount.service" /etc/systemd/system/secrets-mount.service
    systemctl daemon-reload
    systemctl enable --now secrets-mount.service || true
  fi
fi

# Install nginx site
NGINX_CONF=/etc/nginx/sites-available/dig-one
NGINX_LINK=/etc/nginx/sites-enabled/dig-one
if [ ! -f "$NGINX_CONF" ]; then
  echo "Installing nginx site for $DOMAIN"
  sed "s/__SERVER_NAME__/$DOMAIN/g" "$REPO_DIR/deploy/nginx/dig-one.conf.template" > "$NGINX_CONF"
  ln -sf "$NGINX_CONF" "$NGINX_LINK"
fi

echo "Testing nginx config and reloading..."
nginx -t
systemctl reload nginx

# Open firewall for HTTP/HTTPS if ufw present
if command -v ufw >/dev/null 2>&1; then
  ufw allow 'Nginx Full' || true
fi

# Optionally obtain Let's Encrypt certificate using certbot (nginx plugin)
if [ "${SKIP_CERT:-false}" = "true" ]; then
  echo "Skipping certificate issuance (SKIP_CERT=true)"
else
  if certbot --nginx -d "$DOMAIN" --agree-tos --non-interactive --email "$EMAIL"; then
    echo "Certificate obtained for $DOMAIN"
  else
    echo "Certificate issuance failed; please check domain DNS and ports (80/443) are reachable"
  fi
fi

# Copy systemd service to start docker-compose on boot
if [ -f "$REPO_DIR/deploy/dig-one-api.service" ]; then
  echo "Installing systemd unit to manage compose stack"
  cp "$REPO_DIR/deploy/dig-one-api.service" /etc/systemd/system/dig-one-api.service
  systemctl daemon-reload
  systemctl enable --now dig-one-api.service
fi

# Start stack via docker-compose
cd "$REPO_DIR"
docker compose up --build -d

echo "Provisioning complete. Visit https://$DOMAIN to see the UI (may require DNS to be set)."