#!/bin/sh
set -e

# Ensure hidden service dir permissions are correct when mounted from host
HS_DIR=/var/lib/tor/hidden_service
if [ -d "$HS_DIR" ]; then
  chmod 700 "$HS_DIR" 2>/dev/null || true
  chown -R debian-tor:debian-tor "$HS_DIR" 2>/dev/null || true
fi

# If enforce-hostkey is set and no known_hosts present, try to auto-fetch it from the configured host
if [ "${CLAWDBOT_ENFORCE_HOSTKEY:-true}" = "true" ] && [ ! -f /run/secrets/known_hosts ]; then
  echo "known_hosts not found in /run/secrets, attempting to fetch using repo script..."
  # script lives at /opt/app/scripts inside the image
  if [ -x /opt/app/scripts/ensure_known_hosts.sh ] && [ -n "${CLAWDBOT_ONION:-}" ]; then
    /opt/app/scripts/ensure_known_hosts.sh "${CLAWDBOT_ONION}" "${CLAWDBOT_SSH_PORT:-22}" || true
    # copy into /run/secrets if it exists in mounted repo
    if [ -f /opt/app/../secrets/known_hosts ]; then
      cp /opt/app/../secrets/known_hosts /run/secrets/known_hosts 2>/dev/null || true
    fi
  fi
fi

# start tor in background
tor &

# Optional: verify image signature and SBOM at container runtime (defense-in-depth)
if [ "${CLAWDBOT_ENFORCE_IMAGE_SIGNATURE:-false}" = "true" ]; then
  if [ -z "${IMAGE_REF:-}" ]; then
    echo "CLAWDBOT_ENFORCE_IMAGE_SIGNATURE is true but IMAGE_REF is not set. Set IMAGE_REF to the image reference (e.g. ghcr.io/...:tag)" >&2
    exit 1
  fi
  echo "Enforcing image signature & SBOM policy for $IMAGE_REF"
  if ! command -v cosign >/dev/null 2>&1; then
    echo "cosign required but not found in image PATH" >&2
    exit 1
  fi
  if ! cosign verify --keyless "$IMAGE_REF"; then
    echo "ERROR: cosign verification failed for $IMAGE_REF" >&2
    exit 1
  fi
  if ! command -v trivy >/dev/null 2>&1; then
    echo "trivy required but not found in image PATH" >&2
    exit 1
  fi
  if ! trivy image --severity HIGH,CRITICAL --exit-code 1 "$IMAGE_REF"; then
    echo "ERROR: trivy found HIGH/CRITICAL vulnerabilities in $IMAGE_REF" >&2
    exit 1
  fi
fi

# Enforce API key on startup if requested
if [ "${CLAWDBOT_ENFORCE_API_KEY:-false}" = "true" ] || [ "${CLAWDBOT_ENFORCE_API_KEY:-1}" = "1" ]; then
  if [ "${CLAWDBOT_API_KEY:-changeme}" = "changeme" ]; then
    echo "CLAWDBOT_ENFORCE_API_KEY is true but CLAWDBOT_API_KEY is still 'changeme' -- refusing to start" >&2
    exit 1
  fi
fi

# wait for Tor SOCKS to be available unless skipped for local emulation
if [ "${CLAWDBOT_SKIP_TOR_WAIT:-false}" != "true" ]; then
  tries=0
  while ! nc -z 127.0.0.1 9050 >/dev/null 2>&1; do
    tries=$((tries+1))
    if [ "$tries" -gt 30 ]; then
      echo "Tor didn't start" >&2
      exit 1
    fi
    sleep 1
  done
else
  echo "Skipping Tor wait (CLAWDBOT_SKIP_TOR_WAIT=true)"
fi

# run the Flask app as unprivileged user
# Ensure Clawdbot SSH key exists (mounted at /run/secrets/clawdbot_key on host)
if [ ! -f /run/secrets/clawdbot_key ]; then
  echo "Clawdbot SSH key not found; generating at /run/secrets/clawdbot_key"
  umask 077
  ssh-keygen -t ed25519 -f /run/secrets/clawdbot_key -N '' -q || {
    echo "Failed to generate SSH key" >&2
  }
  chown app:app /run/secrets/clawdbot_key* 2>/dev/null || true
fi

# Print location of generated files for user visibility
if [ -f /run/secrets/clawdbot_key.pub ]; then
  echo "Clawdbot public key (copy to WSL authorized_keys):"
  cat /run/secrets/clawdbot_key.pub
fi

# ensure bridge log exists and is writable
touch /var/log/bridge_calls.log 2>/dev/null || true
chown app:app /var/log/bridge_calls.log 2>/dev/null || true

# Run with Gunicorn in production; fall back to the Flask dev server for local dev
if command -v gunicorn >/dev/null 2>&1; then
  echo "Starting Gunicorn server..."
  exec su -s /bin/sh app -c "gunicorn --bind 0.0.0.0:5000 --workers 3 --worker-class sync app.app:app"
else
  exec su -s /bin/sh app -c "python -m app.app"
fi
