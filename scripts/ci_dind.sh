#!/bin/sh
set -eu

# Run CI in a docker-in-docker helper container to avoid needing Docker installed locally
# WARNING: this uses privileged container mode and should be run on a trusted host only.

# Usage: ./scripts/ci_dind.sh

DIND_NAME=dind-ci
WORKDIR=$(pwd)

if [ -z "$(command -v docker 2>/dev/null)" ]; then
  echo "Docker CLI required to run this script" >&2
  exit 2
fi

# Start the Docker-in-Docker daemon container
echo "Starting dind daemon ($DIND_NAME)..."
docker run --privileged --rm -d --name "$DIND_NAME" docker:24-dind

trap 'echo "Stopping dind..."; docker stop "$DIND_NAME" >/dev/null 2>&1 || true' EXIT

# Run docker CLI against the dind daemon via network namespace
echo "Running CI inside helper container..."
# Run a one-shot container that uses the dind daemon's network and mounts the repo
docker run --rm --network container:$DIND_NAME -v "$WORKDIR":/workdir -w /workdir docker:24 sh -c '
  set -eu
  apk add --no-cache curl bash git openssh-client py3-pip
  pip install docker-compose
  docker compose build --pull
  docker compose up -d redis
  docker compose up -d dig-one-api
  # wait for service
  for i in $(seq 1 30); do
    if curl -sSf http://127.0.0.1:5000/status >/dev/null 2>&1; then break; fi
    sleep 2
  done
  ./scripts/integration_test.sh || (docker compose logs --no-color dig-one-api && exit 1)
  docker compose down -v
'

echo "CI (DIND) finished successfully"