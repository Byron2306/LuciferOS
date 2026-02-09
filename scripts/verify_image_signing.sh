#!/usr/bin/env bash
set -euo pipefail

# Usage: ./scripts/verify_image_signing.sh <image-ref>
# Example: ./scripts/verify_image_signing.sh ghcr.io/owner/repo/dig-one-api:ci

IMAGE=${1:-}
if [ -z "$IMAGE" ]; then
  echo "Usage: $0 <image-ref>"
  exit 2
fi

# Check required tools
command -v cosign >/dev/null 2>&1 || { echo "cosign not found in PATH. Install from https://github.com/sigstore/cosign/releases"; exit 3; }
command -v trivy >/dev/null 2>&1 || { echo "trivy not found in PATH. Install from https://github.com/aquasecurity/trivy"; exit 3; }
command -v syft >/dev/null 2>&1 || { echo "syft not found in PATH. Install from https://github.com/anchore/syft"; exit 3; }

echo "Verifying cosign signature for image: $IMAGE"
if ! cosign verify --keyless "$IMAGE"; then
  echo "ERROR: cosign verification failed for $IMAGE"
  exit 4
fi

echo "Generating SBOM (JSON) with syft..."
TMP_SBOM="$(mktemp --suffix .sbom.json)"
syft "$IMAGE" -o json > "$TMP_SBOM"
echo "SBOM written to $TMP_SBOM"

# Run trivy image scan and fail on HIGH or CRITICAL vulns
echo "Scanning image for HIGH/CRITICAL vulnerabilities with trivy..."
# trivy returns 0 even when vulnerabilities are found unless exit-code flag is provided
if ! trivy image --severity HIGH,CRITICAL --exit-code 1 "$IMAGE"; then
  echo "ERROR: trivy found HIGH/CRITICAL vulnerabilities in $IMAGE"
  exit 5
fi

# Additional optional checks could be run here (policy, SBOM content checks, etc.)

echo "Image $IMAGE passed signature and SBOM vulnerability checks ✅"
exit 0
