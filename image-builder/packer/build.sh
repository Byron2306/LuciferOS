#!/usr/bin/env bash
set -euo pipefail
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
TEMPLATE="$ROOT/packer/template.json"

if ! command -v packer >/dev/null 2>&1; then
  echo "Packer not found. Install Packer to use this script."; exit 2
fi

cd "$ROOT"
packer validate "$TEMPLATE"
packer build -var "iso_url=${ISO_URL:-https://cdimage.kali.org/kali-2025.4/kali-linux-2025.4-live-amd64.iso}" "$TEMPLATE"
