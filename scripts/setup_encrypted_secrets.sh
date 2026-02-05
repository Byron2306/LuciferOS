#!/bin/sh
set -eu

# Create an encrypted secrets mount using gocryptfs.
# Usage: ./scripts/setup_encrypted_secrets.sh [--password-env VAR] [--init]
# - If --init is passed, it will initialize the encrypted store and prompt for a password (or use env VAR).
# - Subsequent runs without --init will mount the encrypted store at ./secrets.

ENC_DIR=./secrets.enc
MNT_DIR=./secrets
PASS_ENV=""
INIT=false

while [ "$#" -gt 0 ]; do
  case "$1" in
    --password-env) PASS_ENV="$2"; shift 2 ;; 
    --init) INIT=true; shift ;; 
    *) echo "Unknown arg: $1"; exit 2 ;;
  esac
done

if ! command -v gocryptfs >/dev/null 2>&1; then
  echo "gocryptfs not found. Install it (https://github.com/rfjakob/gocryptfs) and re-run this script." >&2
  exit 1
fi

if [ "$INIT" = true ]; then
  echo "Initializing encrypted secrets store at $ENC_DIR"
  mkdir -p "$ENC_DIR"
  if [ -n "$PASS_ENV" ] && [ -n "${!PASS_ENV:-}" ]; then
    printf "%s" "${!PASS_ENV}" | gocryptfs -init -passwd /dev/stdin "$ENC_DIR"
  else
    gocryptfs -init "$ENC_DIR"
  fi
  echo "Now mount with: ./scripts/setup_encrypted_secrets.sh" 
  exit 0
fi

# mount (non-init)
if [ ! -d "$ENC_DIR" ]; then
  echo "Encrypted store not found at $ENC_DIR; initialize with --init first" >&2
  exit 2
fi

mkdir -p "$MNT_DIR"

# mount; prompt for password if necessary
if mountpoint -q "$MNT_DIR"; then
  echo "$MNT_DIR is already mounted"
  exit 0
fi

if [ -n "$PASS_ENV" ] && [ -n "${!PASS_ENV:-}" ]; then
  printf "%s" "${!PASS_ENV}" | gocryptfs -passwd /dev/stdin "$ENC_DIR" "$MNT_DIR"
else
  echo "Mounting $ENC_DIR to $MNT_DIR. You will be prompted for password." 
  gocryptfs "$ENC_DIR" "$MNT_DIR"
fi

echo "Mounted encrypted secrets at $MNT_DIR"