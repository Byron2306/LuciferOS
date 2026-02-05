#!/bin/sh
set -euo pipefail

# Local CI runner: builds images, runs compose services, runs integration test, and scans the built image with Trivy (if available)
# This helps validate changes locally without pushing to GitHub.

if ! command -v docker >/dev/null 2>&1; then
  echo "docker is required to run local CI" >&2
  exit 2
fi

export REDIS_PASSWORD=${REDIS_PASSWORD:-ci_local_pwd}
export CLAWDBOT_API_KEY=${CLAWDBOT_API_KEY:-changeme}

echo "Building images..."
docker compose build --pull

# Start minimal required services (redis + dig-one-api)
docker compose up -d redis
docker compose up -d dig-one-api

# Wait for the application to come up
for i in $(seq 1 30); do
  if curl -sSf http://127.0.0.1:5000/status >/dev/null 2>&1; then
    echo "service ready" && break
  fi
  sleep 2
done

# Run integration test
echo "Running integration test..."
./scripts/integration_test.sh || (docker compose logs --no-color dig-one-api && exit 1)

# Run Trivy scan against built image (optional)
IMAGE_ID=$(docker compose images -q dig-one-api || true)
if [ -n "$IMAGE_ID" ]; then
  if command -v trivy >/dev/null 2>&1; then
    echo "Scanning image with Trivy..."
    trivy image --exit-code 1 "$IMAGE_ID" || echo "Trivy found issues (non-zero exit)"
  else
    echo "Trivy not installed locally; you can use the docker image aquasec/trivy to scan the image" 
  fi
fi

# Tear down
docker compose down -v

echo "Local CI finished successfully"