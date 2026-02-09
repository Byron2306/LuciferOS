#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
IMG_NAME="luciferos-build:latest"

# Build the helper container
docker build -t "$IMG_NAME" -f "$ROOT_DIR/docker/Dockerfile" "$ROOT_DIR/.."

# Run the build in a container with the repo mounted read-only
docker run --rm -v "$ROOT_DIR/..":/work:rw -w /work "$IMG_NAME" bash -lc "cd image-builder && make build-iso"

echo "Build finished; check image-builder/out/ for the ISO (if created)"
