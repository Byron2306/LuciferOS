#!/usr/bin/env bash
set -euo pipefail

# QA checks for built ISO
# Usage: ./qa_checks.sh /path/to/iso

ISO=${1:-}
if [[ -z "$ISO" ]]; then
  echo "Usage: $0 /path/to/iso"
  exit 2
fi

TMP_ISO_MNT=/tmp/iso-mnt-$$
TMP_SQFS_MNT=/tmp/sqfs-mnt-$$
mkdir -p "$TMP_ISO_MNT" "$TMP_SQFS_MNT"

cleanup() {
  sudo umount "$TMP_SQFS_MNT" >/dev/null 2>&1 || true
  sudo umount "$TMP_ISO_MNT" >/dev/null 2>&1 || true
  rm -rf "$TMP_ISO_MNT" "$TMP_SQFS_MNT"
}
trap cleanup EXIT

# Mount ISO
sudo mount -o loop "$ISO" "$TMP_ISO_MNT"

# Find squashfs filesystem (common live-build path)
SQFS=$(find "$TMP_ISO_MNT" -type f -iname '*.squashfs' | head -n1 || true)
if [[ -z "$SQFS" ]]; then
  echo "ERROR: no squashfs found inside ISO; contents:" >&2
  find "$TMP_ISO_MNT" -maxdepth 3 -type f -printf '%p\n' || true
  exit 3
fi

echo "Found squashfs: $SQFS"

# Mount squashfs
sudo mount -o loop,ro "$SQFS" "$TMP_SQFS_MNT"

# Check for firstboot script and systemd unit
MISSING=0
if [[ -f "$TMP_SQFS_MNT/usr/local/bin/firstboot.sh" ]]; then
  echo "OK: firstboot script present"
else
  echo "MISSING: /usr/local/bin/firstboot.sh"; MISSING=1
fi

if [[ -f "$TMP_SQFS_MNT/lib/systemd/system/firstboot.service" ]] || [[ -f "$TMP_SQFS_MNT/etc/systemd/system/firstboot.service" ]]; then
  echo "OK: firstboot systemd unit present"
else
  echo "MISSING: firstboot.service"; MISSING=1
fi

# Check repo snapshot included anywhere in ISO
REPO_TAR=$(find "$TMP_ISO_MNT" -iname 'repo.tar.gz' | head -n1 || true)
if [[ -n "$REPO_TAR" ]]; then
  echo "OK: repo snapshot present at: $REPO_TAR"
else
  echo "MISSING: repo.tar.gz in ISO"; MISSING=1
fi

# Compute SHA256
sha256sum "$ISO" > "$PWD/iso.sha256"

if [[ $MISSING -ne 0 ]]; then
  echo "QA CHECKS FAILED"
  exit 4
fi

echo "QA checks passed, iso.sha256 written to $PWD/iso.sha256"
