#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
OUT_DIR="$ROOT_DIR/out"
mkdir -p "$OUT_DIR"

# Create a gzipped tarball of the repo, excluding build artifacts and the out directory
tar -czf "$OUT_DIR/repo.tar.gz" --exclude 'out' --exclude '.git' --exclude 'image-builder/out' -C "$ROOT_DIR/.." .

echo "Created $OUT_DIR/repo.tar.gz"
